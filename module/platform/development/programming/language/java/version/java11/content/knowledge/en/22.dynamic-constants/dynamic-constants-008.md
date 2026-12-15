# `BootstrapMethodError` and Diagnosing Dynamic Constant Resolution Errors in Java 11

## Objectives

Starting with **Java 11**, the JVM supports **dynamic class-file constants** (*condy*) per **JEP 309**. Unlike `CONSTANT_String` which holds a literal, `CONSTANT_Dynamic` holds a **symbolic reference** associated with a bootstrap method (BSM). When the JVM needs the value at an `ldc` instruction, it resolves the BSM along with its arguments, invokes the BSM, and checks the returned value. When that process fails to satisfy the contract, one of the most important errors is **`java.lang.BootstrapMethodError`**.

This lesson focuses on **`BootstrapMethodError` and diagnosing resolution failures**, not merely listing exception names. You will:

1. Identify `CONSTANT_Dynamic` tag **17**, classfile **major version 55** (Java 11), `BootstrapMethods`, `CONSTANT_MethodHandle`, and `ldc/ldc_w/ldc2_w`.
2. Distinguish **loading/verifying the classfile**, **resolving the symbolic reference**, **invoking the bootstrap**, **converting the result**, and **caching success/failure**.
3. Understand that a condy BSM typically receives **`MethodHandles.Lookup`, `String`, `Class<?>`** plus static args if declared.
4. Distinguish errors caused by **bootstrap signature**, exceptions inside the BSM, incompatible return types, `null` for primitives, and linkage errors occurring *before* invocation.
5. Know that **`BootstrapMethodError extends LinkageError`**, not the `Exception` branch; learn how to inspect `getCause()` and reflection exception wrappers.
6. Understand why a failed dynamic constant resolution does not automatically "retry" when configuration changes, and recognize that the JVM can **invoke the BSM concurrently** during concurrent first-resolution.
7. Run a Java 11 program **with no external libraries** that emits real condy classfiles itself and tests the JVM with multiple failure/success scenarios.
8. Use `javap -v -c` and a checklist to diagnose errors coming from bytecode generators, shading, classloaders, modules, and dependency versions.

Per the Special Note, this lesson uses only knowledge still applicable in modern JDKs. No internal `jdk.internal.*` APIs or obsolete synthetic approaches are used. Behaviors belonging to the JVM Specification and Java 11 Javadoc remain meaningful on newer JDKs.

## 1. The `CONSTANT_Dynamic` Model

### 1.1. Classfile Structure

Per JVMS `4.4.10, an entry has the form:

~~~text
CONSTANT_Dynamic_info {
    u1 tag;                         // 17
    u2 bootstrap_method_attr_index; // points to entry in BootstrapMethods
    u2 name_and_type_index;         // name + field descriptor
}
~~~

`CONSTANT_Dynamic` does not hold a precomputed value, but rather **instructions for computing the value**. `name_and_type_index` references a `CONSTANT_NameAndType` containing an unqualified name and a **field descriptor**, such as `Ljava/lang/String;` or `I`. `BootstrapMethods` (JVMS `4.7.23) designates a `CONSTANT_MethodHandle` for the BSM along with zero or more static arguments.

~~~text
GeneratedGood.class (major 55)
  constant pool:
    ... Methodref bootstrap(...)
    ... MethodHandle REF_invokeStatic ...
    ... NameAndType good:Ljava/lang/String;
    ... Dynamic bootstrap[0], good:Ljava/lang/String;

  BootstrapMethods:
    [0] bootstrap MethodHandle, static arguments=[]

  static String value():
    ldc_w #Dynamic
    areturn
~~~

The diagram above is not verbatim `javap` output; constant-pool indices are assigned by the JVM/compiler and vary per classfile. When `value()` runs, `ldc_w` references the dynamic entry, requiring the resolved value or triggering an error at the use site.

**Classfile tag 17 exists only from Java 11 / major version 55 onward**. A Java 8 JVM has no valid support for this entry kind.

### 1.2. Condy Is Not `invokedynamic`

| | Condy | Invokedynamic |
| --- | --- | --- |
| Constant-pool tag | `CONSTANT_Dynamic` = **17** | `CONSTANT_InvokeDynamic` = **18** |
| Instruction | `ldc` / `ldc_w` / `ldc2_w` | `invokedynamic` |
| Descriptor used | Field descriptor | Method descriptor |
| Third bootstrap arg | `Class<?>` | `MethodType` |
| Bootstrap result | A **constant value** matching declared type | A `CallSite` with matching target type |
| Can throw BME? | Yes | Yes |

`BootstrapMethodError` has existed since Java 1.7 for `invokedynamic`. However, **condy started in Java 11**. When reading a stack trace, identify whether the site is `ldc_w Dynamic` or `invokedynamic` before deciding the error category.

### 1.3. JVM Phases

~~~text
class loading / verification
    |
    +-- bad classfile -> ClassFormatError / VerifyError
    |
    v
first relevant use of a CONSTANT_Dynamic
    |
    +-- resolve BSM MethodHandle
    +-- resolve field descriptor type
    +-- resolve static bootstrap arguments
    +-- invoke bootstrap
    +-- convert result to descriptor type
    |
    +-- success: cache constant
    +-- failure: cache resolution failure
~~~

**Successful class loading does not prove a dynamic constant can resolve.** Errors may surface only at the first relevant `ldc`. Conversely, bytecode formatting errors can appear before the BSM runs. Do not confuse resolution with a Java static field initializer `<clinit>` or `ExceptionInInitializerError`.

## 2. Bootstrap Method Contract

### 2.1. Basic Signature

~~~java
public static Object bootstrap(MethodHandles.Lookup lookup,
                               String name, Class<?> type) {
    return "ready";
}
~~~

This is an **illustrative snippet** requiring `import java.lang.invoke.MethodHandles`. The JVM prepares:

~~~text
arg[0] = Lookup for the class CONTAINING the condy symbolic reference
arg[1] = String constant name
arg[2] = Class constant type per field descriptor
arg[3..] = static args, if declared by BootstrapMethods
~~~

`lookup.lookupClass()` is the class needing to resolve the constant, **not necessarily the class owning the bootstrap method**. When a BSM uses `MethodHandles` or reflection, verify actual classloader/module/lookup permissions rather than assuming it holds all privileges of a helper class.

### 2.2. First Parameter Must Be `Lookup`

For **`CONSTANT_Dynamic`**, **JVMS 11 `5.4.3.6 requires the first parameter in the BSM descriptor to be `MethodHandles.Lookup`**. If the descriptor starts with `String`/`Object` instead of `Lookup`, resolution fails with **`BootstrapMethodError`** before the BSM is called.

Subsequent parameters can undergo `MethodHandle.invokeWithArguments` conversions and valid varargs handling. The form `(Lookup, String, Class<?>)` plus explicit static args is the clearest and easiest to test.

### 2.3. Static Args Can Fail Before the Outer Bootstrap

~~~text
Dynamic OUTER
  └─ static argument = Dynamic INNER
         ├─ INNER resolves  -> OUTER BSM is invoked
         └─ INNER fails     -> OUTER BSM may NOT HAVE RUN YET
~~~

If a static arg references a broken type or broken condy, the JVM may stop during the argument-preparation step. **Do not equate a BME on OUTER with the body of OUTER's BSM necessarily having executed.**

Static-arg cycles such as A → B → A are invalid. The JVMS specifies failing with `StackOverflowError` when a condy depends on itself in that manner; bytecode generators should forbid cycles rather than creating infinite recursion.

## 3. `BootstrapMethodError` and Error Categories

### 3.1. Inheritance Hierarchy

~~~text
java.lang.Throwable
  java.lang.Error
    java.lang.LinkageError
      java.lang.BootstrapMethodError
~~~

`BootstrapMethodError` is a **linkage error**, not a checked `Exception` or `RuntimeException`. `catch (Exception)` will not catch it. In production systems, this error generally requires fixing the classfile/BSM/library/loader or deployment, not an ordinary HTTP retry.

### 3.2. Error Classification Table

| Cause | Phase | Outcome per JVMS |
| --- | --- | --- |
| First parameter of condy BSM is not `Lookup` | Resolve bootstrap handle descriptor | **`BootstrapMethodError`** |
| BSM throws `IllegalStateException` | Invocation | **`BootstrapMethodError` with `getCause()` as original exception** |
| BSM throws `AssertionError` | Invocation | **`AssertionError` propagated directly**, not wrapped in BME |
| BSM returns `Integer` for `String` descriptor | Conversion | **`BootstrapMethodError`**, no automatic `toString()` |
| BSM returns `null` for primitive descriptor `I` | Conversion | **`BootstrapMethodError`** since `null` cannot unbox |
| BSM returns `null` for reference descriptor `Ljava/lang/String;` | Conversion | **Valid** |
| Bootstrap target method missing or signature changed | Resolve `MethodHandle` | `NoSuchMethodError` / matching `LinkageError` |
| Bootstrap owner missing at runtime | Resolve method/class | `NoClassDefFoundError` / `LinkageError` |
| Caller lacks access to bootstrap | Access check | `IllegalAccessError` / matching `LinkageError` |
| Invalid classfile version/tag/attribute structure | Load/verify | `ClassFormatError` / `VerifyError` before BSM |
| Invalid nested dynamic argument | Resolve static args | Propagates static argument failure; outer BSM may not run |
| Cyclic condy static args | Resolve args | `StackOverflowError` per JVMS |

**Not every error involving a "bootstrap" is a BME.** Some errors happen *before* invocation, some *inside* the BSM, and some *after* invocation during result conversion.

### 3.3. Why Inspect `getCause()`?

For a non-`Error` exception from a BSM, the trace typically looks like:

~~~text
java.lang.BootstrapMethodError: ...
    at GeneratedFail.value(...)
Caused by: java.lang.IllegalStateException: failure-marker
    at CondyResolutionDemo.bootstrap(...)
~~~

This is a **diagram**; exact messages and frame formatting vary across JVM versions. From the surface BME alone, you cannot determine the root cause. Follow `Throwable.getCause()` to find `IllegalStateException`, classloader mismatches, argument type mismatches, or dependency errors.

When using `Method.invoke` to call a generated method, an **`InvocationTargetException`** wrapper is added by **the reflection API**, not by condy linkage. Unwrap it before inspecting the BME.

## 4. Resolution Caching and Concurrency

### 4.1. Success Is Cached

Per JVMS `5.4.3, once a dynamic constant symbolic reference in the runtime constant pool resolves successfully, subsequent uses of **that same reference** reuse the computed value. The bootstrap is not re-run on sequential uses merely to recompute the same value.

Thus **condy is not a factory invoked on every request**. If a bootstrap reads configuration at resolution time, changing configuration later will not automatically update an already-resolved constant.

### 4.2. Failures Are Remembered Too

Once resolution fails, subsequent uses continue failing; **the bootstrap does not automatically re-run** for that same symbolic reference.

~~~text
t0: ready = false
    GeneratedRecoverA.value()  -> BSM throws
                                 JVM reports BME
t1: ready = true
    GeneratedRecoverA.value()  -> still fails (not retried)
t2: GeneratedRecoverB.value()  -> different runtime constant pool
                                 BSM can run afresh and succeed
~~~

`A` and `B` are **two separate classes**, each with its own runtime constant pool. They can share a bootstrap method and constant name without sharing a single JVM-wide condy cache.

**Do not use object identity `firstError == repeatedError` as the sole check**, especially across reflection and wrappers. In the example, verify the **BSM invocation count** on BME failure paths, along with the expected exception type/cause as specified.

### 4.3. Concurrent First-Resolution Is an Important Case

JVMS `5.4.3.6 allows multiple threads trying to resolve a symbolic reference simultaneously to **concurrently invoke the bootstrap method handle**. The JVM selects **one** result to install, and the results of other invocations are discarded.

Therefore **you cannot assert the BSM runs strictly once across every multithreaded race**, even though uses **after resolution** do not re-run it. Bootstraps should be idempotent, thread-safe, and free of business side effects expecting exactly-once execution such as sending emails, processing payments, or mutating hard-to-roll-back data.

## 5. Runnable JVM Program: Generating Java 11 Condy Classfiles

To prove **a real BME from `ldc_w CONSTANT_Dynamic`**, rather than a simulated `throw new BootstrapMethodError()`, this program generates version 55 classfiles using **`ByteArrayOutputStream`, `DataOutputStream`**, and `ClassLoader.defineClass`.

The example uses constant-pool tags `Utf8 (1)`, `Class (7)`, `Methodref (10)`, `NameAndType (12)`, `MethodHandle (15)`, and `Dynamic (17)`. A `BootstrapMethods` attribute links the handle with the `Dynamic` entry. The code of `value()` runs `ldc_w` and `areturn/ireturn`, letting the JVM execute resolution per specification rules.

**This is a minimal classfile generator for testing**, not a production bytecode framework. No external libraries or `--add-exports` are used.

### 5.1. File `CondyResolutionDemo.java`

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.InvocationTargetException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public final class CondyResolutionDemo {
    private static final ConcurrentHashMap<String, AtomicInteger> CALLS =
            new ConcurrentHashMap<>();
    private static volatile boolean repaired;

    public static Object bootstrap(MethodHandles.Lookup lookup,
                                   String name, Class<?> type) {
        CALLS.computeIfAbsent(name, n -> new AtomicInteger())
                .incrementAndGet();
        if ("good".equals(name)) return "resolved-good";
        if ("failure".equals(name))
            throw new IllegalStateException("failure-marker");
        if ("recover".equals(name)) {
            if (!repaired) throw new IllegalArgumentException("not-ready");
            return "recovered";
        }
        if ("wrongType".equals(name)) return Integer.valueOf(99);
        if ("nullInt".equals(name)) return null;
        if ("nullRef".equals(name)) return null;
        if ("fatal".equals(name)) throw new AssertionError("fatal-marker");
        throw new IllegalArgumentException("Unknown constant " + name);
    }

    public static Object badBootstrap(String notLookup,
                                      String name, Class<?> type) {
        CALLS.computeIfAbsent("badBootstrap", n -> new AtomicInteger())
                .incrementAndGet();
        return "never";
    }

    private static int count(String name) {
        AtomicInteger i = CALLS.get(name);
        return i == null ? 0 : i.get();
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    @FunctionalInterface
    interface Writer {
        void write(DataOutputStream output) throws IOException;
    }

    private static final class Pool {
        private final List<byte[]> entries = new ArrayList<>();

        int add(int tag, Writer writer) {
            ByteArrayOutputStream memory = new ByteArrayOutputStream();
            try {
                DataOutputStream out = new DataOutputStream(memory);
                out.writeByte(tag);
                writer.write(out);
                out.flush();
            } catch (IOException impossible) {
                throw new AssertionError(impossible);
            }
            entries.add(memory.toByteArray());
            return entries.size();
        }

        int utf8(String value) {
            return add(1, out -> out.writeUTF(value));
        }

        int type(String internalName) {
            int name = utf8(internalName);
            return add(7, out -> out.writeShort(name));
        }

        int nameAndType(String name, String descriptor) {
            int n = utf8(name);
            int d = utf8(descriptor);
            return add(12, out -> {
                out.writeShort(n);
                out.writeShort(d);
            });
        }

        int methodRef(String owner, String name, String descriptor) {
            int c = type(owner);
            int nt = nameAndType(name, descriptor);
            return add(10, out -> {
                out.writeShort(c);
                out.writeShort(nt);
            });
        }

        void write(DataOutputStream out) throws IOException {
            out.writeShort(entries.size() + 1);
            for (byte[] entry : entries) out.write(entry);
        }
    }

    private static byte[] generate(String binaryName, String constantName,
                                   String descriptor, boolean badSignature) {
        String owner = "CondyResolutionDemo";
        String signature =
                "(Ljava/lang/invoke/MethodHandles$Lookup;"
              + "Ljava/lang/String;Ljava/lang/Class;)Ljava/lang/Object;";
        String invalidSignature =
                "(Ljava/lang/String;Ljava/lang/String;"
              + "Ljava/lang/Class;)Ljava/lang/Object;";
        Pool pool = new Pool();
        int thisClass = pool.type(binaryName);
        int objectClass = pool.type("java/lang/Object");
        int methodRef = pool.methodRef(owner,
                badSignature ? "badBootstrap" : "bootstrap",
                badSignature ? invalidSignature : signature);
        int handle = pool.add(15, out -> {
            out.writeByte(6);
            out.writeShort(methodRef);
        });
        int nameType = pool.nameAndType(constantName, descriptor);
        int dynamic = pool.add(17, out -> {
            out.writeShort(0);
            out.writeShort(nameType);
        });
        int valueName = pool.utf8("value");
        int valueDescriptor = pool.utf8("()" + descriptor);
        int codeName = pool.utf8("Code");
        int bootstrapName = pool.utf8("BootstrapMethods");

        ByteArrayOutputStream memory = new ByteArrayOutputStream();
        try {
            DataOutputStream out = new DataOutputStream(memory);
            out.writeInt(0xCAFEBABE);
            out.writeShort(0);
            out.writeShort(55);
            pool.write(out);
            out.writeShort(0x0021); // public super
            out.writeShort(thisClass);
            out.writeShort(objectClass);
            out.writeShort(0); // interfaces
            out.writeShort(0); // fields
            out.writeShort(1); // methods
            out.writeShort(0x0009); // public static
            out.writeShort(valueName);
            out.writeShort(valueDescriptor);
            out.writeShort(1); // one Code attribute
            out.writeShort(codeName);
            out.writeInt(16); // Code attribute length
            out.writeShort(1); // max_stack
            out.writeShort(0); // max_locals
            out.writeInt(4); // bytecode: ldc_w #dynamic; xreturn
            out.writeByte(0x13); // ldc_w
            out.writeShort(dynamic);
            out.writeByte("I".equals(descriptor) ? 0xAC : 0xB0);
            out.writeShort(0); // exception handlers
            out.writeShort(0); // nested Code attributes
            out.writeShort(1); // class attributes
            out.writeShort(bootstrapName);
            out.writeInt(6); // one bootstrap, zero static arguments
            out.writeShort(1);
            out.writeShort(handle);
            out.writeShort(0);
            out.flush();
        } catch (IOException impossible) {
            throw new AssertionError(impossible);
        }
        return memory.toByteArray();
    }

    static final class Isolated extends ClassLoader {
        Isolated() {
            super(CondyResolutionDemo.class.getClassLoader());
        }

        Class<?> add(String name, byte[] bytes) {
            return defineClass(name, bytes, 0, bytes.length);
        }
    }

    private static Object invoke(Class<?> clazz) throws Throwable {
        try {
            return clazz.getMethod("value").invoke(null);
        } catch (InvocationTargetException error) {
            throw error.getCause();
        }
    }

    private static <T extends Throwable> T expect(Class<T> expected,
                                                  Class<?> clazz)
            throws Throwable {
        Object unexpected;
        try {
            unexpected = invoke(clazz);
        } catch (Throwable error) {
            if (expected.isInstance(error)) return expected.cast(error);
            throw new AssertionError("Expected " + expected.getName()
                    + " but got " + error.getClass().getName(), error);
        }
        throw new AssertionError("Expected " + expected.getName()
                + " but method returned " + unexpected);
    }

    public static void main(String[] args) throws Throwable {
        Isolated loader = new Isolated();
        byte[] goodBytes = generate("GeneratedGood", "good",
                "Ljava/lang/String;", false);
        if (args.length == 1) {
            Files.write(Path.of(args[0], "GeneratedGood.class"), goodBytes);
        }
        Class<?> good = loader.add("GeneratedGood", goodBytes);
        check(count("good") == 0, "bootstrap should be deferred");
        System.out.println("PASS no bootstrap during class definition");

        check("resolved-good".equals(invoke(good)), "first resolved value");
        check("resolved-good".equals(invoke(good)), "cached value");
        check(count("good") == 1, "successful resolution cached");
        System.out.println("PASS successful condy cached");

        Class<?> fail = loader.add("GeneratedFail",
                generate("GeneratedFail", "failure",
                        "Ljava/lang/String;", false));
        BootstrapMethodError first = expect(BootstrapMethodError.class, fail);
        check(first.getCause() instanceof IllegalStateException,
                "original unchecked exception is cause");
        check("failure-marker".equals(first.getCause().getMessage()),
                "original exception message retained");
        expect(BootstrapMethodError.class, fail);
        check(count("failure") == 1,
                "failed resolution cached without bootstrap retry");
        System.out.println("PASS BootstrapMethodError cause and caching");

        Class<?> wrong = loader.add("GeneratedWrong",
                generate("GeneratedWrong", "wrongType",
                        "Ljava/lang/String;", false));
        expect(BootstrapMethodError.class, wrong);
        check(count("wrongType") == 1,
                "wrong return type was produced by bootstrap");
        System.out.println("PASS incompatible result type rejected");

        Class<?> noInt = loader.add("GeneratedNullInt",
                generate("GeneratedNullInt", "nullInt", "I", false));
        expect(BootstrapMethodError.class, noInt);
        check(count("nullInt") == 1, "primitive null was produced");
        System.out.println("PASS null primitive constant rejected");

        Class<?> nullRef = loader.add("GeneratedNullRef",
                generate("GeneratedNullRef", "nullRef",
                        "Ljava/lang/String;", false));
        check(invoke(nullRef) == null && count("nullRef") == 1,
                "null reference is valid for String descriptor");
        System.out.println("PASS null reference constant allowed");

        Class<?> bad = loader.add("GeneratedBadSignature",
                generate("GeneratedBadSignature", "badSignature",
                        "Ljava/lang/String;", true));
        expect(BootstrapMethodError.class, bad);
        check(count("badBootstrap") == 0,
                "invalid first parameter rejected before invocation");
        System.out.println("PASS invalid bootstrap signature rejected");

        Class<?> fatal = loader.add("GeneratedFatal",
                generate("GeneratedFatal", "fatal",
                        "Ljava/lang/String;", false));
        AssertionError original = expect(AssertionError.class, fatal);
        check("fatal-marker".equals(original.getMessage()),
                "Error class preserved");
        System.out.println("PASS direct Error propagation");

        Class<?> recoverA = loader.add("GeneratedRecoverA",
                generate("GeneratedRecoverA", "recover",
                        "Ljava/lang/String;", false));
        BootstrapMethodError before = expect(
                BootstrapMethodError.class, recoverA);
        check(before.getCause() instanceof IllegalArgumentException,
                "original recover failure");
        repaired = true;
        expect(BootstrapMethodError.class, recoverA);
        check(count("recover") == 1,
                "same constant pool entry stays failed");
        Class<?> recoverB = loader.add("GeneratedRecoverB",
                generate("GeneratedRecoverB", "recover",
                        "Ljava/lang/String;", false));
        check("recovered".equals(invoke(recoverB)),
                "independent class can resolve after repair");
        check(count("recover") == 2,
                "one attempt per independent constant pool entry");
        System.out.println("PASS independent runtime constant pools");

        System.out.println("ALL CONDY BOOTSTRAP TESTS PASSED");
    }
}
~~~

### 5.2. Compile Command and Stdout

In the directory containing `CondyResolutionDemo.java`:

~~~bash
javac --release 11 -encoding UTF-8 CondyResolutionDemo.java
java CondyResolutionDemo .
~~~

The `.` argument makes the program also write `GeneratedGood.class` into the current directory for `javap` inspection. If you do not want the extra file, run `java CondyResolutionDemo` with no arguments.

**Expected stdout when all assertions pass:**

~~~text
PASS no bootstrap during class definition
PASS successful condy cached
PASS BootstrapMethodError cause and caching
PASS incompatible result type rejected
PASS null primitive constant rejected
PASS null reference constant allowed
PASS invalid bootstrap signature rejected
PASS direct Error propagation
PASS independent runtime constant pools
ALL CONDY BOOTSTRAP TESTS PASSED
~~~

Explanation:

- **Define does not call BSM:** right after creating the class, the `good` counter is `0`; resolution starts only when calling `value` needing `ldc_w`.
- **Success caching:** two uses of the same reference have only one BSM invocation in the sequential test.
- **Non-Error exception:** `IllegalStateException` becomes the cause of `BootstrapMethodError`; inspect `getCause()` instead of guessing messages.
- **Failure caching:** the second attempt still fails without incrementing the BSM counter.
- **Type/null mismatch:** `Integer` cannot convert to `String`, `null` cannot unbox to `int`; a `null` `String` reference is accepted.
- **Wrong first argument:** a BSM whose first parameter is `String` is rejected prior to invocation; the bad BSM counter stays `0`.
- **Error propagation:** `AssertionError` propagates directly; the demo does not rely on exception wrapper identity or Error retry counts across providers.
- **Independent pools:** a failed constant entry is not retried, yet a different generated class with its own pool can resolve once configuration is repaired.

### 5.3. Verifying with `javap`

After running `java CondyResolutionDemo .`:

~~~bash
javap -v -c -classpath . GeneratedGood
~~~

Landmarks to verify:

~~~text
major version: 55

Constant pool:
  ... = MethodHandle   6:#... // REF_invokeStatic ...
  ... = Dynamic        #0:#... // good:Ljava/lang/String;

public static java.lang.String value();
  Code:
     0: ldc_w #...  // Dynamic #0:good:Ljava/lang/String;
     3: areturn

BootstrapMethods:
  0: #... REF_invokeStatic CondyResolutionDemo.bootstrap:...
~~~

The excerpt is **illustrative**, not fixed output. Tools may change constant-pool indices and formatting. If a class gets `ClassFormatError`, check version, constant-pool references, `Code` attribute length, `BootstrapMethods` index, and descriptor before debugging the BSM.

## 6. Diagnostic Workflow for Resolution Errors in Projects

### Step 1. Collect the Full `Throwable` Chain

If the error is wrapped by reflection, unwrap it:

~~~java
Throwable current = error;
while (current instanceof InvocationTargetException
        && current.getCause() != null) {
    current = current.getCause();
}
for (Throwable cause = current; cause != null;
        cause = cause.getCause()) {
    System.err.println(cause.getClass().getName()
            + " : " + cause.getMessage());
}
~~~

This is an **illustrative snippet** assuming `error` and imports are in place. Do not log passwords, secrets, tokens, or sensitive data from static args/BSMs.

### Step 2. Distinguish `Dynamic` from `InvokeDynamic`

Open the exact **deployed artifact** with `javap -v -c`, and check whether it is `ldc_w Dynamic` or `invokedynamic InvokeDynamic`. The latter requires investigating `CallSite`/`MethodType`, rather than applying condy `Class<?>` return assumptions.

### Step 3. Check Bootstrap Handle and Args

Check method owner, method descriptor, reference kind, leading `Lookup`, constant name, field descriptor, static arguments, and return type. An inaccessible BSM or missing target method can throw a linkage error **before the BSM body runs**.

### Step 4. Inspect the Runtime Environment

Compare:
- Running JDK and classfile major version.
- Dependency versions of bootstrap helpers, shaded class names, and generated bytecode.
- Defining classloader/module of owner/return types. Two types with **the same binary name but different defining loaders** do not necessarily share runtime identity.
- Proper module visibility, exports/opens for the intended purpose, without slapping on `--add-opens` indiscriminately.
- Constant-pool entries and bootstrap static args for cycles or missing dependencies.

### Step 5. Remember That Errors Are Cached

If the same condy has already failed, subsequent uses keep failing; the bootstrap does not auto-re-run. Do not retry blindly. Fix the classfile, library version, access rights, or restart the appropriate lifecycle/deployment. Do not spawn unbounded classloaders to evade the cache.

### Step 6. Test Across Phases

| Phase | Errors You May See | Action |
| --- | --- | --- |
| **Load/verify** | `ClassFormatError`, `VerifyError` | Fix classfile structure / bytecode generator |
| **Resolve handle/args** | `NoSuchMethodError`, `NoClassDefFoundError`, `IllegalAccessError` | Fix classpath/modules, target descriptor, static args |
| **Invoke BSM** | BME with non-Error cause, direct Error | Fix BSM logic; never swallow errors |
| **Convert result** | BME from null primitive / wrong type | Match declared field descriptor |
| **Use after failure** | Same reference still fails, BSM does not retry | Fix deployment/lifecycle; do not flip a flag and retry |

## 7. Common Mistakes

1. Treating `BootstrapMethodError` as an `Exception`: it actually inherits `Error → LinkageError`.
2. Treating every BME as `invokedynamic`: Java 11 condy also uses BME.
3. Treating a `CONSTANT_Dynamic` entry as a Java static field initializer: it is a runtime constant-pool reference.
4. Ignoring the BME cause and relying solely on message text.
5. Failing to unwrap reflection's `InvocationTargetException` in test assertions.
6. Using a BSM whose first parameter is not `Lookup` for condy.
7. Having a BSM return the wrong type and expecting the JVM to auto-`toString()` or auto-parse JSON.
8. Thinking both null references and null primitives fail.
9. Assuming a BSM throwing `Error` is always wrapped into BME.
10. Overlooking static-argument and method-handle resolution failures before BSM execution.
11. Thinking successful class loading proves the BSM has resolved.
12. Thinking every `ldc_w` invokes the bootstrap again.
13. Changing config and retrying a failed constant expecting it to recompute.
14. Putting non-idempotent side effects in a BSM despite potential concurrent first-resolution.
15. Comparing throwable wrapper identity as the sole contract.
16. Using old bytecode tools that do not understand tag 17 / classfile 55.
17. Failing to inspect the actual artifact after shading/relocation/agent instrumentation.
18. Confusing linker errors with Java class initialization errors.
19. Catching `Throwable` everywhere and returning a fallback as if it were JVM-validated.
20. Reaching for `jdk.internal.*` internal APIs as a default workaround instead of `javap` and public-API tooling.

## 8. FAQ and Checklist

**1. Which Java version introduced dynamic constants?** — Java 11, constant-pool tag 17, classfile 55.0.

**2. What does a condy BSM receive?** — `Lookup`, `String name`, `Class<?> type`, then static args if any.

**3. What if the BSM throws `IllegalArgumentException`?** — The JVM reports `BootstrapMethodError` with the original exception in `getCause()` when the failure happens during invocation.

**4. What if the BSM throws `AssertionError`?** — The `Error` can propagate directly without BME wrapping.

**5. What if the BSM returns `null` for `String` and `int`?** — Reference `String` can accept `null`; primitive `int` cannot unbox it, so it fails.

**6. After a failed resolution, does calling again re-run the BSM?** — Not for that same failed dynamic constant symbolic reference.

**7. Do two generated classes using the same BSM share a cache?** — Not by default, because they have separate runtime constant pools.

**8. Can two concurrent BSM invocations occur for one condy?** — Yes during concurrent resolution; the JVM picks one result and discards the others.

**9. What should you inspect in `javap`?** — `Dynamic`, `BootstrapMethods`, method handle descriptor, `ldc/ldc_w/ldc2_w`, and classfile major version.

**10. What matters most when handling BME?** — Classify the failure phase accurately, read the cause, check bytecode + runtime, understand failure caching, and fix the root cause instead of retrying blindly.

**Checklist:**

- [ ] Classfile ≥55, tag 17, valid `BootstrapMethods` index and field descriptor.
- [ ] Bootstrap handle resolves, descriptor has `Lookup` as first parameter.
- [ ] Static arguments resolve cleanly and form no cycles.
- [ ] Return value matches the field descriptor; distinguish primitive vs reference `null`.
- [ ] Handle `BootstrapMethodError` separately from direct `Error`.
- [ ] Read `getCause()` and unwrap reflection wrappers.
- [ ] Account for success/failure caching and concurrent first-resolution.
- [ ] Compile with `javac --release 11`, run all PASS test cases.
- [ ] Run CI on a Java 11 runtime if production truly requires a Java 11 baseline.

## 9. Official References

1. [JEP 309 — Dynamic Class-File Constants](https://openjdk.org/jeps/309)
2. [JVMS Java 11 `4.4.10 — CONSTANT_Dynamic_info](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.4.10)
3. [JVMS Java 11 `4.7.23 — BootstrapMethods attribute](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.23)
4. [JVMS Java 11 `5.4.3 — Resolution and caching](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.3)
5. [JVMS Java 11 `5.4.3.6 — Bootstrap invocation and error handling](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.3.6)
6. [Java SE 11 — BootstrapMethodError](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/BootstrapMethodError.html)
7. [Java SE 11 — ConstantBootstraps](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/ConstantBootstraps.html)
8. [Java SE 11 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
9. [Java SE 11 — MethodHandle.invokeWithArguments](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandle.html)
10. [JVMS Java 11 `6.5 — ldc/ldc_w/ldc2_w](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-6.html#jvms-6.5.ldc)
11. [JVMS Java 26 `5.4.3.6 — checking current specification rules](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-5.html#jvms-5.4.3.6)
