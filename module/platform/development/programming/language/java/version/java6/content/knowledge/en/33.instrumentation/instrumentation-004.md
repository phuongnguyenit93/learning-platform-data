# Instrumentation: `retransformClasses` and Differences from `redefineClasses`

## Learning objectives

In modern Java, the **Java Instrumentation API** in package `java.lang.instrument` enables a Java agent to observe and transform a class's bytecode when the class is loaded, or update methods of a class **already loaded into the JVM**. Two easily confused APIs are **`Instrumentation.retransformClasses(Class<?>...)`** and **`Instrumentation.redefineClasses(ClassDefinition...)`**. Both can change the code executed on subsequent method calls, yet **the bytecode starting point, how transformers are invoked, and who supplies the new classfile differ**.

This lesson focuses directly on **`retransformClasses` and its differences from `redefineClasses`**, using only API contracts still supported on Java 17/Java SE 26. After this lesson, you will be able to:

1. Understand `Instrumentation`, `ClassFileTransformer`, `ClassDefinition`, Java agent `premain`, and manifest capabilities.
2. Explain why **`retransformClasses`** is a mechanism to **re-run the transformation pipeline** from the class's starting bytecode, rather than **automatically reading a new `.class` from disk**.
3. Explain that **`redefineClasses`** accepts a **replacement classfile `byte[]` supplied by the caller**, typically for hot code replacement when code has been recompiled.
4. Know the difference between `addTransformer(transformer, false)` and `addTransformer(transformer, true)`.
5. Describe how **retransformation-incapable transformers have their previous output reused without being re-invoked**, whereas retransformation-capable transformers are invoked again.
6. Understand that **`redefineClasses` can invoke both groups again**, using the new classfile as input.
7. Properly use `isRetransformClassesSupported`, `isRedefineClassesSupported`, and `isModifiableClass`, while understanding that the manifest is a **necessary but insufficient condition**.
8. Distinguish **body/constant-pool transformations** from **schema changes** (fields, methods, method signatures, hierarchy), which standard HotSwap normally rejects.
9. Understand that **static fields/instances are not reset**, **class initializers do not re-run**, and **active stack frames continue with old bytecode**.
10. Run a real demo using `-javaagent`, two transformers, an original class, a separately compiled class of the same name, and a driver program.
11. Read the **9 verified stdout lines** accurately: callback counts, changing method return values, and preserved static state.
12. Handle transform ordering, re-entrancy, class loader identity, compatibility, lifecycle, concurrency, security, and rollback in real applications.

**Version baseline:** `retransformClasses` has been in the API since Java 6 and remains supported. All interfaces/methods in this lesson are current Java SE. The demo is compiled with **`javac --release 17`** and run on **OpenJDK 24.0.2**; Java SE 26 Javadoc is used to cross-check the latest contracts. No obsolete interventions or unsupported internal JDK APIs are used.

---

## 1. Context: when does a Java agent act on bytecode?

A JVM can load a class from a JAR, module, or custom class loader. An agent may need to observe or adjust bytecode in scenarios such as:

- Attaching instrumentation to collect call counts, timing, and coverage.
- Adding tracing/logging logic inside method bodies without editing application source code.
- Replacing an implementation with a recompiled classfile during debugging or an authorized hot patch.
- Updating instrumentation rules for already-running classes.
- Stopping specific probes or swapping them for other probes, subject to compatibility rules.
- Analyzing performance/security in authorized environments.

**An agent is privileged code running inside the target JVM.** A faulty transformer can alter behavior, cause `VerifyError` or `LinkageError`, or affect security and performance. Use only trusted agents and test thoroughly before deployment.

### 1.1. Startup flow of an agent using `-javaagent`

~~~text
java -javaagent:agent.jar -cp out App
                  │
                  ▼
       JVM reads agent JAR manifest
       Premain-Class: DemoAgent
                  │
                  ▼
    DemoAgent.premain(args, Instrumentation)
                  │
                  ▼
        inst.addTransformer(...)
                  │
                  ▼
          JVM loads class Target
                  │
                  ▼
           transform callbacks
                  │
                  ▼
       Transformed bytecode is defined
                  │
                  ▼
            App calls Target.message()
~~~

This is a **startup agent**, requiring no dynamic attach to an already-running JVM. `premain` receives `Instrumentation` from the JVM and registers transformers before `Target` is loaded.

### 1.2. How to obtain an `Instrumentation` instance

Two primary ways per the package specification:

- **Startup agent:** the JVM invokes `public static void premain(String args, Instrumentation inst)` when configured via `-javaagent` or the corresponding launcher-agent mechanism.
- **Runtime/dynamic agent** if supported by the implementation: the JVM invokes `agentmain(String args, Instrumentation inst)`.

Ordinary applications have no valid API to instantiate `new Instrumentation()`; it is an interface whose implementation is supplied by the JVM/agent mechanism. On modern JDKs, dynamic agent loading requires the corresponding **security policy/opt-in**. The demo uses **startup `-javaagent`**, without attaching to an external process.

### 1.3. `Instrumentation` is not a class loader

An agent does not replace `ClassLoader` and does not automatically "reload the whole JVM". It participates in the pipeline **before a class definition is installed**, or modifies method bodies of an already-loaded class when the JVM supports it.

Class identity still depends on **binary name + defining class loader**. Two classes named `com.example.Foo` in two different class loaders can be two distinct `Class<?>` objects. To retransform/redefine, you must select the **exact `Class` object** you intend to process.

---

## 2. Comparing `retransformClasses` and `redefineClasses`

| Criterion | `retransformClasses` | `redefineClasses` |
| --- | --- | --- |
| Primary purpose | Re-run transformations for already-loaded classes | Replace class definition with a newly supplied classfile |
| API | `retransformClasses(Class<?>... classes)` | `redefineClasses(ClassDefinition... definitions)` |
| Caller-supplied input | Target `Class<?>` objects | Pairs of `Class<?>` and replacement `byte[]` |
| Starting bytecode source | Original classfile bytes or bytes from most recent redefinition; layout may differ from original | New classfile bytes from `ClassDefinition` |
| `canRetransform=false` transformer | Not called back again; reuses result from last load/redefine | Callback invoked again |
| `canRetransform=true` transformer | Callback invoked again | Callback invoked |
| With no transformers registered | Usually produces no code changes from classfiles on disk | Can replace method code using replacement classfile |
| Capability gate | `isRetransformClassesSupported()` | `isRedefineClassesSupported()` |
| Manifest capability | `Can-Retransform-Classes: true` | `Can-Redefine-Classes: true` |
| Class eligibility check | `isModifiableClass(clazz)` | `isModifiableClass(clazz)` |
| Changing class schema | Not unrestricted; subject to VM/JVMTI limits | Not unrestricted; subject to VM/JVMTI limits |
| Re-running class initializer | No | No |
| Resetting static/instance state | No | No |
| Active frames | Continue old code until frame finishes | Continue old code until frame finishes |
| If batch fails | No retransformations in batch are applied | No redefinitions in batch are applied |
| Common use cases | Reconfiguring tracing/profiling/counters | Hot-replacing compiled method implementations |

**Key takeaway:** `retransformClasses` works with the **transformer pipeline** and JVM-managed baseline bytecode; `redefineClasses` starts from **replacement classfile bytes**. Calling `retransformClasses(Target.class)` is **not "re-reading `Target.class` from the classpath directory"**.

### 2.1. Essence of retransform

~~~text
Target original BASE
        │
        ▼
[transformer incapable]   BASE → A001   (runs on load)
        │
        ▼
[transformer capable]     A001 → T001   (runs on load)
        │
        ▼
    active Target class
        │
        ▼
retransformClasses(Target.class)
        │
        ▼
JVM rebuilds input based on original BASE
        │
        ▼
[incapable result REUSED] A001          (not called again)
        │
        ▼
[capable RUN AGAIN]      A001 → T002
        │
        ▼
  new code for subsequent method invocations
~~~

The JVM does not take the currently installed `T001` as input and layer `T002` on top in an endless stack. **Incapable results are reapplied per contract; capable transformers run on the reconstructed input.**

### 2.2. Essence of redefine

~~~text
App reads replacement/Target.class
             │
             ▼
        ClassDefinition(
            Target.class,
            replacementBytes
        )
             │
             ▼
inst.redefineClasses(...)
             │
             ▼
New classfile input RDEF
             │
             ▼
[incapable RUN AGAIN] RDEF → A101
             │
             ▼
[capable RUN AGAIN]   A101 → T101
             │
             ▼
   Target class continues with new code
~~~

Unlike retransform, **the caller is responsible for preparing valid replacement classfile bytes**, including matching the target class's binary name, a supported bytecode version, and a VM-valid schema.

### 2.3. Retransforming after a redefinition

Once a class has been redefined, **subsequent retransformations start from the bytes of the most recent redefinition**, rather than reverting to the initial `BASE` classfile.

~~~text
Initial:  BASE → A001 → T001
Retrans:  BASE → [reuse A001] → T002
Redefine: RDEF → A101 → T101
Retrans:  RDEF → [reuse A101] → T102
~~~

The runnable example below verifies all four stages with distinct string values so learners do not have to guess.

---

## 3. Retransformation-capable and incapable transformers

### 3.1. Registering transformers

~~~java
// ILLUSTRATIVE SNIPPET inside premain with Instrumentation inst.
inst.addTransformer(transformerA, false);
inst.addTransformer(transformerB, true);
~~~

- `false`: the transformer **lacks retransformation capability**, yet still runs on **class load** and **class redefine**.
- `true`: the transformer runs on **class load, class redefine, and class retransform**.
- `inst.addTransformer(transformer)` is equivalent to `inst.addTransformer(transformer, false)`.

**Check `isRetransformClassesSupported()` before registering with `true`.** If the JVM configuration lacks support and you register with `true`, the API may throw `UnsupportedOperationException`.

### 3.2. Ordering rules

Per Java SE 26 Javadoc, groups are applied in this order:

1. **Retransformation-incapable** Java transformers.
2. **Retransformation-incapable** native JVMTI transformers.
3. **Retransformation-capable** Java transformers.
4. **Retransformation-capable** native JVMTI transformers.

Within each group, transformers are called in **registration order**. Never assume global registration order alone dictates order across different capability groups.

### 3.3. `canRetransform=false` does not mean "runs only once forever"

This is a common misconception. A transformer without retransformation capability **still runs again during a redefine**, because `redefineClasses` is a different event. Only during **`retransform`** does the JVM reuse its prior transformation result without invoking its callback again.

### 3.4. `canRetransform=true` does not promise the JVM always supports it

Capability depends on JVM configuration and manifest. `Can-Retransform-Classes: true` in a JAR **does not force** every VM to support it. Even when the JVM supports retransformation, a specific class may still be unmodifiable.

### 3.5. `ClassFileTransformer` is currently not a functional interface

Java SE 26 declares **both `transform` overloads with `default` implementations**:

~~~java
// ILLUSTRATIVE SNIPPET of method signatures:
default byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer);

default byte[] transform(
        Module module,
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer);
~~~

Because there are no abstract methods, **you cannot use a lambda** `ClassFileTransformer t = (args) -> ...` as a functional interface on Java 17/24. Use an **anonymous class** or a class implementing `ClassFileTransformer` and **override one overload**. The demo overrides the 6-parameter overload with `Module`.

This is easy to trip over when following old tutorials or guessing from the interface name. In production Java agents, include compilation tests against the exact `--release` your app targets.

### 3.6. Returning `null` and byte array ownership

- Return **`null`**: do not change the classfile bytes at this step.
- Return a **new `byte[]`**: the JVM passes it as input to the next transformer.
- **Never mutate the input `classfileBuffer` directly**.
- Output must be a **valid classfile**.
- For retransform/redefine, output must comply with **legal redefinition schema restrictions**.

Javadoc also states that if a transformer throws an uncaught exception, **the JVM still calls subsequent transformers and continues attempting the load/redefine/retransform**, just like returning `null`. Therefore, **you cannot use `throw` inside `transform` as a guaranteed operation-abort mechanism**. In production, validate, log, and inspect outcomes on the caller side, and use a reliable bytecode library.

### 3.7. `classBeingRedefined`

Inside the callback:

- When a class is **loaded for the first time**, `classBeingRedefined` is normally **`null`**.
- During **retransform or redefine**, `classBeingRedefined` is the corresponding `Class<?>`.

Inspecting this field alone **cannot distinguish retransform from redefine**, since both supply the class object. If an agent must know the mode, coordinate via caller/agent state with concurrency control, or design the transformer around **input bytes and capabilities** rather than guessing the event type.

---

## 4. Capability checks and manifest

### 4.1. Declaring in the agent JAR

~~~text
Manifest-Version: 1.0
Premain-Class: DemoAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true
~~~

Each attribute above is an entry in the **main manifest**. `Premain-Class` is the binary name of the agent entry point. The two `Can-*` flags declare that the agent requests both capabilities. If omitted or set to `false`, the JVM may deny the corresponding operation even if the underlying platform supports it.

### 4.2. Querying JVM configuration

~~~java
// ILLUSTRATIVE SNIPPET.
boolean canRetransform = inst.isRetransformClassesSupported();
boolean canRedefine = inst.isRedefineClassesSupported();
boolean targetModifiable = inst.isModifiableClass(Target.class);
~~~

**All three conditions** should be checked before a demo requiring both operations. Note the distinction:

- `isRetransformClassesSupported()` is a **JVM/agent configuration-wide** capability.
- `isRedefineClassesSupported()` is a **JVM/agent configuration-wide** capability, independent of the retransform flag.
- `isModifiableClass(Target.class)` is a property of **one specific class**.

Both `is*Supported` methods remain constant within a single JVM instance per Java SE 26. `isModifiableClass` **does not depend** on those two flags; it can return `true` even if retransform/redefine is disabled in JVM configuration.

### 4.3. Which classes are unmodifiable?

Per the `Instrumentation` Javadoc, **primitive classes and array classes are never modifiable**. Certain JVM-special, hidden, or internal classes may also be invalid or restricted. Never assume that merely having a `Class<?>` reference makes it modifiable.

~~~java
// ILLUSTRATIVE SNIPPET.
boolean modifiableArray = inst.isModifiableClass(String[].class);
boolean modifiablePrimitive = inst.isModifiableClass(int.class);
// Both classes are unmodifiable per the API contract.
~~~

Do not arbitrarily test redefinition on core JDK classes in production. Class loader, JPMS, and security implications are substantial.

### 4.4. `isModifiableClass=true` does not prove every bytecode change is valid

Even with all flags enabled and a modifiable target, the JVM can still reject **unsupported structural changes**, invalid classfiles, or linker/verifier errors. `isModifiableClass` is only an initial check; **it does not guarantee replacement bytes are valid**.

---

## 5. HotSwap limits and post-modification state

### 5.1. Do not arbitrarily alter the schema

Under the active JVM TI `RedefineClasses`/`RetransformClasses` contract, the following changes **are generally unsupported** in standard HotSwap:

- Adding, removing, or renaming fields.
- Adding, removing, or renaming methods.
- Changing method descriptors/signatures.
- Changing the superclass or implemented interfaces/inheritance.
- Changing sensitive structural classfile attributes such as nest/record/permitted-subclass metadata against VM restrictions.
- Changing the binary name of the redefined class.

**Replacing method bodies** while preserving methods, fields, and hierarchy is the standard use case. When schema changes are required, safer choices are **deploying a new application build** or designing explicit extension/loader isolation. Never treat hot redefinition as "reloading any version of a Java class".

### 5.2. Active stack frames continue executing old bytecode

If a method has an active stack frame running at the moment of retransform/redefine, **the current frame continues with the old bytecode**. New invocations execute the newly installed method version.

~~~text
Thread A enters long-running method (old bytecode)
                 │
JVM redefines/retransforms class
                 │
Thread A continues old frame until return
Thread B calls method anew → uses new bytecode
~~~

Never treat HotSwap as a guarantee that all threads instantaneously synchronize onto new behavior. This is especially important when instrumentation must enforce consistent tracing or security policies across all active requests.

### 5.3. Static initializers do not re-run

`<clinit>` is not re-executed due to retransform/redefine. Existing **static fields retain their values**, and existing object instances are not reconstructed.

In the demo:

- Original `Target` has `private static int state = 5`.
- Replacement `Target` has `private static int state = 999`.
- After `Target` has run, redefinition **does not re-run `<clinit>`**, so `state` keeps incrementing 6 → 7 → 8 → 9 instead of **jumping to 999**.

This gives direct empirical verification that redefinition differs from loading a brand-new class from scratch.

### 5.4. Object identity and state are preserved

References to existing objects keep pointing to the same objects. Static fields are not reset. If a method body change assumes newly initialized state, migration logic will not happen automatically.

To alter behavior safely, replacement code must remain compatible with existing state. Changes to business invariants may require versioned migration/restart rather than HotSwap.

### 5.5. Batch atomicity

Both APIs accept multiple classes in one call:

~~~java
// ILLUSTRATIVE SNIPPET:
inst.retransformClasses(A.class, B.class);

// Or:
inst.redefineClasses(
        new ClassDefinition(A.class, aBytes),
        new ClassDefinition(B.class, bBytes));
~~~

Per the API, if the operation fails, **no class in the batch is updated**. This matters when `A` and `B` depend on each other's APIs.

However, **atomicity when installing class definitions does not automatically roll back in-flight business transactions**. If threads are executing old code, in-flight state must still be handled according to application semantics.

---

## 6. Runnable example: both operations in one agent

The empirical demo creates **four primary source/config files**:

~~~text
instrumentation-demo/
├── src/
│   ├── DemoAgent.java
│   ├── Target.java
│   └── App.java
├── replacement-src/
│   └── Target.java         # Same binary name, different body
├── agent-manifest.mf
├── out/                    # created by javac
├── replacement/            # created by javac
└── agent.jar               # created by jar
~~~

**Note:** There are two files named `Target.java`, located in **two separate source roots** and compiled **separately**. Both define `public final class Target` with identical field/method schemas, differing only in **string literals** and the static initializer value.

Instrumentation goals:

- Original `Target` returns `"BASE"`.
- The **incapable** transformer changes `"BASE"` to `"A001"`.
- The **capable** transformer changes `"A001"` to `"T001"` on initial load.
- On the first retransform, incapable gets no callback, and capable changes the reused result to `"T002"`.
- The replacement classfile returns `"RDEF"`; redefine invokes incapable (`"RDEF"` → `"A101"`) and capable (`"A101"` → `"T101"`).
- Retransforming after redefine reuses `"A101"` and capable produces `"T102"`.

**Technical warning:** To keep the example pure JDK and transparent, the transformer uses a **4-byte ASCII replacement** in the compiled `.class`, requiring the token to occur once with unchanged length. This is a **specialized test-fixture technique**, not a general-purpose classfile parser/rewriter. Production requires a **verified bytecode parser/transformer** (e.g., ASM/Byte Buddy compatible with the target JDK or the current Class-File API depending on version) to properly handle the constant pool, attributes, offsets, frames, and classfile versions. Never use arbitrary byte find-and-replace on real classes.

### 6.1. Original `src/Target.java`

~~~java
public final class Target {
    private static int state = 5;

    public static String message() {
        return "BASE";
    }

    public static int increment() {
        return ++state;
    }
}
~~~

**Schema:** one static `int` field `state`, two static methods `message()` and `increment()`. Body returns `"BASE"`.

### 6.2. Replacement `replacement-src/Target.java`

~~~java
public final class Target {
    private static int state = 999;

    public static String message() {
        return "RDEF";
    }

    public static int increment() {
        return ++state;
    }
}
~~~

Class name, field, and method signatures **remain identical**. `message()` uses a different literal. The value `999` proves `<clinit>` does not re-run: after redefinition, the counter keeps incrementing rather than resetting to `999`.

### 6.3. `src/DemoAgent.java` — startup agent and two transformers

~~~java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.nio.charset.StandardCharsets;
import java.security.ProtectionDomain;

public final class DemoAgent {
    private static Instrumentation instrumentation;
    private static int incapableCalls;
    private static int capableCalls;

    public static void premain(String arguments, Instrumentation inst) {
        instrumentation = inst;
        ClassFileTransformer incapable = new ClassFileTransformer() {
            @Override
            public byte[] transform(Module module, ClassLoader loader,
                    String name, Class<?> type, ProtectionDomain domain,
                    byte[] bytes) {
                if (!"Target".equals(name)) return null;
                incapableCalls++;
                byte[] original = replaceExact(bytes, "BASE", "A001");
                if (original != null) return original;
                byte[] replacement = replaceExact(bytes, "RDEF", "A101");
                if (replacement != null) return replacement;
                throw new IllegalStateException("unexpected original/replacement bytes");
            }
        };
        ClassFileTransformer capable = new ClassFileTransformer() {
            @Override
            public byte[] transform(Module module, ClassLoader loader,
                    String name, Class<?> type, ProtectionDomain domain,
                    byte[] bytes) {
                if (!"Target".equals(name)) return null;
                capableCalls++;
                if (capableCalls <= 2) {
                    return replaceRequired(bytes, "A001",
                            capableCalls == 1 ? "T001" : "T002");
                }
                return replaceRequired(bytes, "A101",
                        capableCalls == 3 ? "T101" : "T102");
            }
        };
        inst.addTransformer(incapable, false);
        inst.addTransformer(capable, true);
    }

    private static byte[] replaceRequired(byte[] bytes, String from, String to) {
        byte[] result = replaceExact(bytes, from, to);
        if (result == null) throw new IllegalArgumentException("missing constant");
        return result;
    }

    private static byte[] replaceExact(byte[] bytes, String from, String to) {
        byte[] left = from.getBytes(StandardCharsets.US_ASCII);
        byte[] right = to.getBytes(StandardCharsets.US_ASCII);
        if (left.length != right.length) throw new IllegalArgumentException("length mismatch");
        int position = -1;
        for (int i = 0; i <= bytes.length - left.length; i++) {
            boolean found = true;
            for (int j = 0; j < left.length; j++) {
                if (bytes[i + j] != left[j]) {found = false; break;}
            }
            if (found) {
                if (position != -1) throw new IllegalStateException("duplicate constant");
                position = i;
            }
        }
        if (position == -1) return null;
        byte[] copy = bytes.clone();
        System.arraycopy(right, 0, copy, position, right.length);
        return copy;
    }

    public static Instrumentation instrumentation() {
        return instrumentation;
    }

    public static String counts() {
        return incapableCalls + "/" + capableCalls;
    }
}
~~~

**Points to distinguish:**

- Explicit implementation, **no lambdas** for `ClassFileTransformer` because the current interface has no abstract method to act as a functional interface.
- `premain` runs before `App.main` and registers both transformers.
- Both transformers match only binary/internal name `"Target"`, leaving JDK classes untouched.
- Incapable has `canRetransform=false`; capable has `true`.
- `replaceExact` creates a **`byte[]` copy** without mutating the input `classfileBuffer`.
- Each token must appear **exactly once** with equal replacement length; otherwise the fixture fails fast.
- Returns `null` for other classes — leaving them unmodified.
- `incapableCalls` and `capableCalls` are **sequential demo-only counters**, not designed for concurrent production class loading. Real transformers need thread safety and must avoid global mutable sequence numbers to determine output.
- If a token is missing and the transformer throws an exception, the JDK may treat it as no transform; hence the test asserts **class behavior + callback counts** rather than treating an exception as a guaranteed rollback command.

### 6.4. `src/App.java` — invoking both APIs

~~~java
import java.lang.instrument.ClassDefinition;
import java.lang.instrument.Instrumentation;
import java.nio.file.Files;
import java.nio.file.Path;

public final class App {
    public static void main(String[] args) throws Exception {
        Instrumentation inst = DemoAgent.instrumentation();
        if (inst == null) throw new IllegalStateException("run with -javaagent");
        System.out.println("capabilities=retransform:"
                + inst.isRetransformClassesSupported()
                + ",redefine:" + inst.isRedefineClassesSupported()
                + ",modifiable:" + inst.isModifiableClass(Target.class));
        if (!inst.isRetransformClassesSupported()
                || !inst.isRedefineClassesSupported()
                || !inst.isModifiableClass(Target.class)) {
            throw new UnsupportedOperationException(
                    "This demo requires both optional capabilities");
        }

        System.out.println("initial=" + Target.message()
                + ",state=" + Target.increment());
        System.out.println("callbacks=" + DemoAgent.counts());

        inst.retransformClasses(Target.class);
        System.out.println("retransform=" + Target.message()
                + ",state=" + Target.increment());
        System.out.println("callbacks=" + DemoAgent.counts());

        byte[] replacementBytes = Files.readAllBytes(
                Path.of("replacement", "Target.class"));
        inst.redefineClasses(new ClassDefinition(Target.class, replacementBytes));
        System.out.println("redefine=" + Target.message()
                + ",state=" + Target.increment());
        System.out.println("callbacks=" + DemoAgent.counts());

        inst.retransformClasses(Target.class);
        System.out.println("afterRedefineRetransform=" + Target.message()
                + ",state=" + Target.increment());
        System.out.println("callbacks=" + DemoAgent.counts());
    }
}
~~~

`App` reads bytes from `replacement/Target.class` solely for redefine; retransform takes no file path or replacement `byte[]`. `ClassDefinition(Target.class, replacementBytes)` binds the running class to the new classfile bytes.

### 6.5. `agent-manifest.mf`

~~~text
Manifest-Version: 1.0
Premain-Class: DemoAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true
~~~

The manifest must have a trailing newline at the end of the file. When packaging the agent JAR, `jar cfm` places the manifest in the JAR per standard layout. **Do not confuse `Can-Retransform-Classes` with `Can-Redefine-Classes`**; they are two independent capabilities.

### 6.6. Creating directories and building on Linux/macOS

At the `instrumentation-demo` root, with files placed as shown in the diagram:

~~~bash
mkdir -p out replacement

# Compile original Target, App, and agent for Java 17.
javac -encoding UTF-8 --release 17 -d out \
      src/DemoAgent.java src/Target.java src/App.java

# Compile a SEPARATE Target binary name, preserving structure.
javac -encoding UTF-8 --release 17 -d replacement \
      replacement-src/Target.java

# Package agent.jar with manifest and agent classes.
jar cfm agent.jar agent-manifest.mf -C out .

# Run app on classpath, launching agent via JVM option.
java -javaagent:agent.jar -cp out App
~~~

**Note:** In the shell, you must create the source and manifest files from the sections above; these commands do not generate source contents. Do not compile both `Target.java` files in a single `javac` call or into the same output folder, as their binary names would collide. The **`replacement`** directory must hold a separately compiled classfile, not a renamed copy of another class's bytecode.

### 6.7. Building on Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force out,replacement | Out-Null
javac -encoding UTF-8 --release 17 -d out src/DemoAgent.java src/Target.java src/App.java
javac -encoding UTF-8 --release 17 -d replacement replacement-src/Target.java
jar cfm agent.jar agent-manifest.mf -C out .
java -javaagent:agent.jar -cp out App
~~~

This is a startup `-javaagent` demo. It does not use the Attach API, require enabling dynamic agent loading, or open a remote JMX port. Run on a controlled **test JVM**; never attach untested agents to production applications.

### 6.8. Exact verified stdout

~~~text
capabilities=retransform:true,redefine:true,modifiable:true
initial=T001,state=6
callbacks=1/1
retransform=T002,state=7
callbacks=1/2
redefine=T101,state=8
callbacks=2/3
afterRedefineRetransform=T102,state=9
callbacks=2/4
~~~

**Actual test run:** Original and replacement sources were compiled **separately** with `javac --release 17` on **OpenJDK 24.0.2**, the agent JAR was built with the manifest above, the program was executed via `java -javaagent:agent.jar -cp out App`, and all **9 lines of stdout matched verbatim**. The test used a temporary folder without touching repository code; temporary files and JARs were deleted after verification.

**On a JVM that does not support both capabilities**, the program intentionally exits with an explicit `UnsupportedOperationException` instead of producing the nine-line output. That is an **appropriate safeguard**; never promise every JVM supports HotSwap. Production tools need fallbacks when the runtime lacks support.

---

## 7. Decoding the 9 output lines: exact causes

### 7.1. Capability line

~~~text
capabilities=retransform:true,redefine:true,modifiable:true
~~~

Both capabilities are supported by the demo JVM, and the loaded `Target` class is modifiable. This reflects the **tested runtime**, not a universal assumption.

### 7.2. Initial load

~~~text
initial=T001,state=6
callbacks=1/1
~~~

- Compiler bytecode contains literal `BASE`.
- Incapable transformer converts `BASE` → `A001` and increments count=1.
- Capable transformer converts `A001` → `T001` and increments count=1.
- `Target.message()` returns `T001`.
- First call to `Target.increment()` advances initial static `state` 5 → 6.
- Because load invoked both transformers, counts are `1/1`.

### 7.3. First retransform

~~~text
retransform=T002,state=7
callbacks=1/2
~~~

- App calls **`inst.retransformClasses(Target.class)`**.
- The JVM reapplies the incapable result from initial load **without invoking its callback**, so incapable count remains **1**.
- Capable callback runs again, transforming `A001` → `T002`; count rises to **2**.
- Method now returns `T002`.
- Static `state` remained 6 and increments to 7.

This is direct proof of the rule that **retransform does not re-invoke incapable transformers**.

### 7.4. Redefine with replacement classfile

~~~text
redefine=T101,state=8
callbacks=2/3
~~~

- App reads `replacement/Target.class` containing literal `RDEF`.
- `ClassDefinition` passes new bytes into `redefineClasses`.
- Incapable callback **is invoked again**, changing `RDEF` → `A101`; count rises to **2**.
- Capable callback is also invoked, changing `A101` → `T101`; count rises to **3**.
- Method returns `T101`.
- Even though replacement source has initializer `state = 999`, the class already existed so `<clinit>` **does not re-run**; counter continues from 7 → 8.

### 7.5. Retransform after redefine

~~~text
afterRedefineRetransform=T102,state=9
callbacks=2/4
~~~

- Because the class was redefined, the **baseline bytes** for retransformation are the replacement `RDEF` (with redefinition effects per contract), not `BASE`.
- Incapable effect `A101` is **reused**, count stays **2**.
- Capable callback re-runs `A101` → `T102`, count rises to **4**.
- Static `state` continues 8 → 9.

**No step re-reads `Target.class` from `out` or `replacement` automatically when calling `retransform`.** Only the prior `redefine` supplied the replacement bytes into the VM.

### 7.6. Callback count matrix

| Stage | Cumulative incapable callbacks | Cumulative capable callbacks | Method result | Static state after increment |
| --- | ---: | ---: | --- | ---: |
| Initial load | 1 | 1 | T001 | 6 |
| Retransform | 1 | 2 | T002 | 7 |
| Redefine | 2 | 3 | T101 | 8 |
| Retransform after redefine | 2 | 4 | T102 | 9 |

This sequence is produced **deliberately using a single JVM and a single `Target`**. A production agent handling thousands of classes/threads must never use a global `capableCalls` counter to infer stage or control output; it is strictly a fixture aid.

---

## 8. Classfile source and transformer lifecycle

### 8.1. "Initial bytes" are not guaranteed byte-for-byte identical to disk

The retransform Javadoc makes clear that initial classfile bytes may **differ in layout/constant pool ordering** from the original `byte[]`, even though program semantics remain equivalent. Certain attributes may be absent. Consequently:

- Do not hash the binary input inside `transform` and assume it must equal the file on disk.
- Do not rely on fixed constant pool indices.
- Do not hardcode byte offsets across different JDKs/compilers.
- Do not treat `classfileBuffer` in a transform call as a permanent immutable original class snapshot.
- Use a proper parser/bytecode library to modify arbitrary classes.

### 8.2. Re-entrant class loading and `LinkageError`

Transformer code executes in a sensitive context: the JVM is defining or updating a class. If inside the callback you invoke code that forces loading the same class being transformed or intertwined dependencies, you can trigger `ClassCircularityError`/`LinkageError`.

**Best practices:**

- Filter early by `className`/loader/module before doing work.
- Avoid initializing heavy dependencies inside callbacks.
- Never call business code of the class currently being transformed.
- Keep logging minimal so it does not trigger recursive class loading.
- Preload required agent dependencies where appropriate.
- Do not transform core JDK classes unless the agent has been thoroughly reviewed.
- Include fail-safes to skip out-of-scope classes.

### 8.3. Modify code only, do not add fields

A profiler adding timing before/after a method should **transform method bytecodes** without adding fields or structural members to an already-loaded class. When injecting helper calls into bytecode, avoid recursive instrumentation and ensure the helper class is accessible across class loader/module boundaries.

If a transformation requires a new field to store state, standard HotSwap may reject it. Use an **external per-class/per-method registry** or structures prepared at initial class load, still carefully managing memory and resources.

### 8.4. Registering a transformer multiple times

`addTransformer` technically permits registering the same object multiple times, yet **the Javadoc strongly discourages it**. Duplicate registration can cause the same transform logic to apply repeatedly, producing invalid bytecode or extra overhead.

Track lifecycle and call **`removeTransformer(transformer)`** when no longer needed. However, due to concurrent class loading, **callbacks may still arrive after removal**. Production agents must remain idempotent and thread-safe during shutdown.

### 8.5. `removeTransformer` does not automatically "undo" transformed classes

Removing a transformer stops future class definitions from passing through it, yet **does not immediately restore bytecode of already-transformed classes**. Rolling back active changes requires a retransformation/redefinition plan.

In particular, **incapable transformations may already have been applied to the class**; simply unregistering does not revert installed output.

### 8.6. Multiple agents and conflicts

A single JVM can run multiple Java agents:

~~~bash
java -javaagent:tracing-agent.jar -javaagent:coverage-agent.jar -cp app Main
~~~

Transformers are composed by group/order and may modify bytecode emitted by a prior agent. If two agents alter the same method under conflicting assumptions, the result can corrupt `StackMapTable`, frames, exception tables, or semantics.

Do not assume `"agent A precedes agent B"` on the CLI means every transform strictly follows that order across capability groups. Javadoc specifies **grouping by `canRetransform`** first, then registration order within each group.

---

## 9. Exceptions and class format limits

### 9.1. Errors to distinguish

| Exception/Error | Situation |
| --- | --- |
| `UnmodifiableClassException` | A target class cannot be modified |
| `UnsupportedOperationException` | JVM config lacks method support or structural change is unsupported |
| `ClassFormatError` | Bytes do not form a valid classfile |
| `NoClassDefFoundError` | Internal binary name in replacement does not match the class |
| `UnsupportedClassVersionError` | Classfile version is unsupported by the VM |
| `ClassCircularityError` | Circularity in class/linkage |
| `LinkageError` | Other linkage failure |
| `NullPointerException` | Argument array or required element is `null` |
| `ClassNotFoundException` | Present in `redefine`'s `throws` clause for compatibility; Javadoc states the method cannot throw it under the current contract |

**Never catch and swallow `Throwable` at the outer boundary and claim "hot patch succeeded".** When a transformation fails, reporting must preserve target, operation, cause, and batch status.

### 9.2. Throwing from a transformer does not guarantee the operation fails

`ClassFileTransformer` Javadoc: if a `transform` callback throws an exception, subsequent callbacks may still be invoked and the JVM still **attempts** the class load/redefine/retransform. Hence a transformer cannot guarantee aborting the whole request merely by throwing inside its callback.

If strict failure enforcement is needed, validate classfiles/replacements beforehand, define a policy for callback exceptions, and check outcomes after the operation.

### 9.3. Multiple classes in one request

~~~java
// ILLUSTRATIVE SNIPPET:
inst.retransformClasses(ServiceA.class, ServiceB.class);
~~~

The JVM attempts to update a set of class definitions atomically to support coordinated changes across classes. If any class is unmodifiable or a replacement is invalid, per API **no class is updated**. Still, the caller must inspect outcomes/exceptions; business state already touched by methods is not rolled back.

### 9.4. Never swap arbitrary binary names

`ClassDefinition(Target.class, bytesForOtherClass)` is invalid input: the classfile must carry the **exact binary name of the target**. If the replacement adds new fields/methods or uses an unsupported version, the JVM may reject it.

That is why the demo has **two `Target.java` files with the same name** and different compiled output, without altering the binary name or schema.

---

## 10. Choosing the API in practice

### 10.1. Use `retransformClasses` when

- The agent already has a capable transformer and wants to **reapply instrumentation** to already-loaded classes.
- You need to toggle logging/tracing/metrics logic **in how the transformer emits bytecode**, with thread safety and clear configuration.
- The VM already manages baseline classfiles, and the caller should not supply new classfile bytes.
- You want the same transformer code to handle both class load and retransform.
- Class schema restrictions and active-frame behavior are acceptable.

Example: a metrics agent initially omits probes on a method; after an operator updates an allowlist, it retransforms the class to **insert probes for future invocations**.

### 10.2. Use `redefineClasses` when

- You already have **replacement `.class` bytes** from a verified compile/build.
- You need to replace an existing method implementation without generating bytecode from the original transform pipeline.
- A debugger/hot-patch tool has verified binary compatibility between versions.
- You need to act **on a set of related classes** in one call.
- Not re-running class initializers and not migrating state are acceptable.

Example: a debugging tool recompiles the body of `calculate()` while preserving fields and method descriptors; the JVM redefines the class from the new bytes.

### 10.3. When should you restart/redeploy instead of HotSwap?

- Changing fields, methods, hierarchy, record components, or major public contracts.
- Altering state invariants that require migration.
- Requiring all active requests to switch to new behavior simultaneously.
- Rolling out/rolling back across multiple JVM instances by version.
- Bytecode verifier/module/class-loader compatibility is hard to guarantee.
- Changes carry high risk or lack sufficient tests/observability.
- Lacking operator approval or agent trust controls.

In most production systems, **versioned rolling deployments with health checks** are a safer maintenance option than trying to use instrumentation to replace an entire application.

### 10.4. Comparison with class loader reloading

A new class loader can define **a class with the same binary name yet a distinct `Class` identity**. That is not `redefineClasses` on the old `Class` object; references, reflection, services, and static state can belong to different class definitions.

Simply adding a new JAR to the classpath or creating a new `ClassLoader` **does not update references already pointing to the old class**. Plugin hot reload requires a dedicated class-loader and lifecycle architecture, not merely `retransform`.

---

## 11. Current notes for Java 17–26

### 11.1. Do not assume dynamic attach is always available

The current package spec describes startup `-javaagent`, agents packaged in executable JARs, and agents running inside active JVMs. **Runtime agent loading is implementation- and security-policy-dependent**. On modern HotSpot, dynamic loading triggers warnings and involves an opt-in mechanism around `-XX:+EnableDynamicAgentLoading`; avoid this route unless you have a real need and operational authorization.

The demo uses a **startup agent**, so it requires no dynamic attach and never attempts to bypass warnings/policies.

### 11.2. `java.instrument` is a standard module

When using JPMS:

~~~java
// ILLUSTRATIVE SNIPPET module-info.java for an app/module importing java.lang.instrument.
module demo.instrumentation {
    requires java.instrument;
}
~~~

The demo sources compile on the classpath/unnamed module; there is no `module-info.java`, so no module descriptor configuration is needed. If a target resides in a named module and the transformer must access helper classes, valid **exports/opens/reads/access** must be accounted for. HotSwap does not automatically bypass JPMS restrictions.

### 11.3. 5-arg and 6-arg `ClassFileTransformer` overloads

Since Java 9, an overload accepts **`Module`**. To work with current callbacks:

~~~java
new ClassFileTransformer() {
    @Override
    public byte[] transform(
            Module module,
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            java.security.ProtectionDomain domain,
            byte[] bytes) {
        return null;
    }
};
~~~

Override the 6-arg overload as shown, or the 5-arg overload under the delegation contract. Never treat `ClassFileTransformer` as a functional interface.

### 11.4. Choosing a bytecode library

On Java 17+, libraries like ASM or Byte Buddy are commonly used to manage classfile transforms. When selecting one:

- Match the library version to the target JDK's **classfile major version**.
- Verify `StackMapTable`/frames, constant pool, method descriptors, and module metadata.
- Add negative tests for invalid classes/redefinition restrictions.
- Avoid transforming all JDK classes unnecessarily.
- Measure overhead, GC allocations, and throughput.
- Have a rollback/troubleshooting workflow.

Never use byte-array substring replacement in production just because a demo worked for one controlled literal.

### 11.5. Do not conflate `premain` with `agentmain`

`premain` runs at startup and can register transformers before most application classes load. A runtime agent's `agentmain` usually runs **after some classes have already loaded**; to affect existing classes, you must use retransform/redefine subject to capabilities and target modifiability.

This is why `retransformClasses` is useful for dynamic instrumentation — yet load-time transformation remains the earlier step when an agent is already present.

---

## 12. Test strategy for Java agents

### 12.1. Unit tests for bytecode transformers

Test that the transformer receives valid fixture bytes and:

- Returns `null` for out-of-scope classes.
- Returns a new `byte[]` when the target matches.
- **Does not mutate** the input buffer.
- Produces a valid classfile.
- Changes only what is permitted without altering schema.
- Produces no unintended cumulative effects across repeated calls.
- Behaves sensibly when a constant/token is absent.
- Handles `className == null` or `loader == null` (bootstrap) if within scope.
- Does not trigger recursive loading/self-transformation.
- Does not keep race-prone global state in production.

A proper **classfile parser** makes tests far more trustworthy than byte-replacing fixtures.

### 12.2. `-javaagent` integration test

Verify:

1. Agent manifest includes `Premain-Class`.
2. Both `Can-*` attributes are set accurately.
3. JVM support flags are read dynamically, not hardcoded.
4. Target class is genuinely modifiable.
5. Incapable + capable transformers run at load time.
6. Retransform does not re-invoke incapable, yet re-invokes capable.
7. Redefine uses new replacement `.class` bytes and invokes both groups.
8. Retransform after redefine uses the latest redefinition's baseline.
9. Static state is not reset and existing instances are not recreated.
10. Active-frame behavior is verified in an isolated sandbox if relevant.
11. Class schema is unchanged.
12. Classes outside the allowlist are not transformed.
13. Different target class loaders do not crash or hang the JVM.

The runnable example verified items 1–9 in a **real test JVM**; the remaining checks should be added for production systems.

### 12.3. Testing invalid class schemas

In an isolated test JVM, you can build a replacement version:

~~~java
// ILLUSTRATIVE SNIPPET showing a schema change; DO NOT put in main demo.
public final class Target {
    private static int state = 999;
    private static long newField = 1L; // Violates standard HotSwap limits.
    public static String message() { return "RDEF"; }
    public static int increment() { return ++state; }
}
~~~

Attempting to redefine with a new field may be rejected with `UnsupportedOperationException` or a VM-specific error. **Never run this negative test on a production JVM.** Verify exceptions, batch atomicity, and startup behavior in a separate test process.

### 12.4. Testing replacement with wrong binary name

~~~text
ClassDefinition(Target.class, bytesOfOtherName.class)
           │
           ▼
  NoClassDefFoundError or classfile-name mismatch error
~~~

This case is documented in the Javadoc. Production code should validate binary names and classfile bytes before calling the JVM. A file named `Target.class` on the filesystem **does not guarantee its bytes declare class `Target`**.

### 12.5. Testing absence of capability

There are two independent gates:

~~~java
// ILLUSTRATIVE policy SNIPPET.
if (!inst.isRetransformClassesSupported()) {
    // Do not call retransform.
}
if (!inst.isRedefineClassesSupported()) {
    // Do not call redefine.
}
~~~

If a capability is unavailable, there is no reason to force a call expecting an exception to "enable" the feature. Use a different JVM/test configuration or gracefully disable the feature.

### 12.6. Bytecode correctness and verifier

Also test:

- Classfile version newer than runtime.
- Invalid `StackMapTable` frames.
- Invalidly transformed `try`/`catch` tables.
- Circularity in referenced classes.
- Missing module exports/opens.
- Duplicate class names across class loaders.
- Multiple agents transforming the same methods.
- Concurrent class loads/retransforms.
- Threads executing old methods during HotSwap.
- JIT deoptimization/performance after redefinition.
- Failure rollback and restart fallback.
- Resource leaks from transformer registrations/caches.

Never conclude a transform is safe just because `javac` compiles the agent; the **classfile output** must pass JVM verification and behave properly.

---

## 13. Production: risks and safeguards

### 13.1. Agents are privileged components

An agent can read/write class bytecode and alter logging or security checks, so it requires:

- Binary provenance and artifact integrity.
- Code review and allowlisting of target classes/methods.
- Signatures/checksums/controlled distribution per organizational policy.
- Restricted privileges for deploying/launching agents.
- Never allowing untrusted users to upload an agent JAR.
- Never automatically attaching agents to other JVMs outside approved scope.
- Auditing who requested it, why, when, which version, and which target classes.
- Canary/test JVM rollout before production.

Even when intended only for profiling, a buggy transformer can prevent startup or corrupt execution. For startup agents, an uncaught exception in `premain` can abort the JVM before `main`.

### 13.2. Concurrency and consistent behavior

`ClassFileTransformer.transform` can be invoked concurrently during class loading/retransformation. Never use static mutable counters like the demo to decide stages/behavior in a real agent.

When updating multiple classes, batch appropriately, avoid callback deadlocks, keep transform config thread-safe, and account for old active frames.

### 13.3. Performance

Instrumentation can add CPU and allocation costs per method call. Account for:

- Number of instrumented methods.
- Hot path vs. cold path.
- Tracing depth and cardinality.
- Allocation overhead and GC.
- Tail latency (p95/p99).
- Sampling and throttling mechanisms.
- Rollback when overhead exceeds budget.

Never retransform all JDK classes or all loaded classes every few milliseconds. Use exact target selection and bounded operations.

### 13.4. Observation, error reporting, and auditing

Record bounded diagnostic fields:

~~~text
event=instrumentation_retransform
targetClass=com.example.Target
classLoaderId=app-loader
agentVersion=1.2.0
capability=retransform
result=success
durationMs=...
correlationId=...
~~~

This is an illustrative log format, not demo output. Never log raw classfile bytes, secrets, tokens, customer data, or internal code to public endpoints. On failure, keep detailed causes in controlled internal diagnostics.

### 13.5. Rollback is not `removeTransformer`

To roll back:

1. Identify baseline classfile bytes **matching the classloader/module/version**.
2. Know all registered transformers and their ordering, including the incapable group.
3. Choose the appropriate redefine/retransform approach for rollback.
4. Verify installed output bytes and method behavior after rollback.
5. Account for old active frames still running until completion.
6. If consistency cannot be guaranteed, restart/rolling-redeploy.

**Never promise that removing the agent JAR from the classpath or calling `removeTransformer` will immediately restore all running code.**

### 13.6. Modern dynamic attach security policy

The JDK 26 package specification emphasizes that dynamic agent loading is **implementation-specific** and emits warnings; HotSpot provides an opt-in flag around `EnableDynamicAgentLoading`. Organizations should respect JVM/process policies and avoid workarounds for unauthorized agent attach. For demos and legitimate production deployments, **startup `-javaagent`** offers cleaner privilege management and reproducibility.

---

## 14. Common mistakes and fixes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Thinking `retransform` reads a new classfile from disk | Patch does not apply as expected | Use `redefine` with `ClassDefinition` bytes |
| Thinking `redefine` uses original bytes + pipeline | Wrong baseline | `redefine` starts from supplied replacement bytes |
| Forgetting `Can-Retransform-Classes` in manifest | Capability is `false` | Declare it and check VM support |
| Forgetting `Can-Redefine-Classes` in manifest | `redefine` unavailable | Declare it separately |
| Calling `addTransformer(t, true)` when unsupported | `UnsupportedOperationException` | Check `isRetransformClassesSupported` |
| Assuming `isModifiableClass` alone is enough | Unsupported structural change | Check capability + bytes/schema |
| Assuming `canRetransform=false` never gets called again | Wrong during `redefine` | Remember `redefine` invokes both groups |
| Assuming incapable transform re-runs on `retransform` | Wrong counts/behavior | JVM reuses prior output |
| Treating `classBeingRedefined != null` as certainly `redefine` | Confused with `retransform` | Do not infer event type from this field alone |
| Treating `ClassFileTransformer` as a functional interface | `javac` reports no abstract method | Anonymous class / `implements` |
| Mutating `classfileBuffer` directly | Violates contract | Create a `byte[]` copy |
| Throwing from transformer to "abort" | JVM still attempts load/transform | Validate/handle at proper boundary |
| Hardcoding constant pool byte offsets | Breaks on other JDKs | Use a classfile parser/library |
| Changing binary name in `ClassDefinition` | Name mismatch | Compile replacement with the same class name |
| Adding new fields/methods | HotSwap may reject it | Keep schema / redeploy |
| Changing superclass/interfaces | Invalid | Redeploy |
| Expecting static initializer to re-run | State stays | Explicit migration/restart |
| Expecting static counters to reset | Static values remain | Lifecycle-aware state handling |
| Expecting active frames to switch immediately | Frames keep running old code | Design transition/rollout |
| Assuming thread safety from single-thread test | Races in production agent | Thread-safe transformer/config |
| Registering same transformer twice | Transform applied multiple times | Manage registrations |
| Treating `removeTransformer` as rollback | Old code remains installed | Re-transform/redefine/redeploy |
| Arbitrarily transforming core JDK classes | Circularity/`LinkageError` | Strict allowlist |
| Ignoring grouping with multiple agents | Wrong ordering | Follow spec incapable/capable groups |
| Running tests on a JVM lacking capability and calling it a code bug | Optional VM feature | Conditional skip/fallback |
| Ignoring dynamic attach security warnings | Operational risk | Startup agent or approved opt-in |
| Ignoring classloader identity | Confuses same-named classes | Target exact `Class<?>` |
| Ignoring runtime classfile version | `UnsupportedClassVersionError` | Build with compatible `--release` |
| Not verifying callback output | Invalid code fails installation | Integration verification |
| Hot-patching production without auditing | Cannot trace changes | Change control and logs |

---

## 15. Practice exercises

1. Run the demo and explain all 9 lines of stdout.
2. Why does the incapable callback count stay `1` after retransform yet increase to `2` after redefine?
3. Change original literal `BASE` to `BASE2` without updating the transformer; predict the failure and verify in a sandbox.
4. Change capable outputs `T001`/`T002` to another equal-length token pair; verify method behavior.
5. Remove `Can-Retransform-Classes` from the manifest, observe capabilities, and check handling.
6. Remove `Can-Redefine-Classes` and observe independent capabilities.
7. Query `isModifiableClass` for `String[].class` and `int.class`, explaining why both are `false`.
8. Call `retransformClasses` with a zero-length array and verify it is a no-op.
9. Call `redefineClasses` with zero-length definitions and verify it is a no-op.
10. Add a third transformer in the incapable group; check ordering and reuse.
11. Add a third transformer in the capable group; check callback ordering.
12. Override the 5-arg `transform` instead of the 6-arg; explain default delegation.
13. Try creating a `ClassFileTransformer` lambda in Java 17 and read the compile error; fix with an anonymous class.
14. Log `classBeingRedefined == null` on initial load and `!= null` on subsequent updates.
15. Create a replacement classfile with a different binary name and test the failure in a separate test JVM.
16. Create a replacement adding a new field and observe structural restrictions on the tested runtime.
17. Create a replacement changing the signature of `message()` and observe the unsupported change.
18. Modify the method body while keeping the schema and run `redefine`.
19. Explain why replacement source `state=999` does not reset static state after `redefine`.
20. Add an instance field to original `Target` and verify existing object state survives retransform/redefine.
21. Build an active frame waiting on a `CountDownLatch`, perform a retransform, and compare old vs. new invocations.
22. Create two interdependent classes `A`/`B` and test a valid batch redefinition.
23. Make class `B` invalid in the batch and verify the API reports failure with neither class updated.
24. Write a unit test checking that the transformer does not mutate input `byte[]`.
25. Use a classfile parser to verify the transformed classfile and bytecode version are valid.
26. Create a module with `module-info.java` requiring `java.instrument` and build with JPMS.
27. Load a target class in a separate `ClassLoader` and identify the exact `Class` object.
28. Test `removeTransformer` and explain why already-installed code does not auto-revert.
29. Create two agents and observe transformer ordering across capability groups.
30. Test attaching an agent with an authorized tool in a test VM, respecting security/opt-in policy.
31. Measure instrumentation overhead on hot paths before and after.
32. Emit an audit event for retransform/redefine containing target, version, and outcome.
33. Design a rollback plan if a hot patch turns out invalid.
34. Test agent callbacks under concurrent class loading; avoid demo-style global state.
35. Write a canary checklist before running production instrumentation.
36. Explain why `retransformClasses` is not classloader reloading.
37. Build a capability matrix across JDK 17, JDK 21, and JDK 26 for the deployed VMs' optional capabilities.
38. Design a deterministic retransform transformer relying solely on input bytes and snapshotted config.
39. Note that the `ClassDefinition` constructor does not clone the input `byte[]`; deduce that callers must keep the buffer consistent until used.
40. Write documentation distinguishing baseline classfile bytes, transformer output, and installed method versions.

---

## 16. Implementation checklist

- [ ] Agent JAR and `Premain-Class` properly configured.
- [ ] Agent provenance verified, source reviewed, and deployment permissions appropriate.
- [ ] `isRetransformClassesSupported` checked before `retransform`.
- [ ] `isRedefineClassesSupported` checked before `redefine`.
- [ ] `Can-Retransform-Classes` and `Can-Redefine-Classes` declared accurately and independently.
- [ ] `isModifiableClass` checked for every target.
- [ ] Distinguish target `Class<?>` from replacement classfile bytes.
- [ ] Do not mistake `retransform` for reloading a classfile from disk.
- [ ] Do not mistake `redefine` for generating bytecode from the original automatically.
- [ ] Capable/incapable transformers have proper lifecycles.
- [ ] Understand group ordering: incapable before capable.
- [ ] Incapable has no `retransform` callback yet its prior output is reused.
- [ ] `redefine` invokes both transformer groups.
- [ ] Retransform after redefine uses the latest redefine's baseline.
- [ ] Do not use lambdas for `ClassFileTransformer` in Java 17+.
- [ ] Transformer returns `null` or a new `byte[]`; never mutates input.
- [ ] Bytecode transformation uses a reliable parser/library in production.
- [ ] Do not add/remove/rename fields/methods or alter hierarchy against restrictions.
- [ ] Replacement classfile has identical binary name and compatible version/schema.
- [ ] Do not assume static initializers re-run.
- [ ] Do not assume static/instance fields reset.
- [ ] Account for active stack frames and transitional behavior.
- [ ] Tests cover invalid schemas, class versions, class loaders, and classfile structure.
- [ ] Unit tests cover transformer output and ordering.
- [ ] Real integration test using `-javaagent` and verifying demo behavior.
- [ ] Multi-class operations have failure handling and a rollback/restart plan.
- [ ] Agent targets only allowlisted classes; restricts core JDK classes.
- [ ] No recursive loading in callbacks; concurrent invocations handled.
- [ ] Do not accidentally register the same transformer multiple times.
- [ ] `removeTransformer` is not mistaken for undoing installed bytecode.
- [ ] Dynamic agent loading obeys VM policy without bypassing security.
- [ ] Change control, auditing, canary, and overhead monitoring in place.
- [ ] Never log classfile bytes, tokens/secrets, or PII.
- [ ] When schema/behavior changes are too large, deploy/restart rather than forcing HotSwap.
- [ ] Build/test on the target Java version and supported classfile versions.

## Conclusion

**`retransformClasses` and `redefineClasses` can both update code in an already-loaded class, yet they are not synonymous.** Retransform asks the JVM to re-run **retransformation-capable transformers** from baseline bytes (reusing incapable transformer output), whereas redefine accepts **replacement classfile bytes** directly from the caller and re-invokes transformers down the pipeline.

More importantly, **there is no way to freely alter class schemas, reset static state, or force active method frames to switch instantaneously to new code** using these APIs alone. Capability checks, manifest flags, class modifiability, binary compatibility, bytecode validation, and agent security are mandatory prerequisites for safe operation.

The Java 17+ example verified this cleanly with one startup agent, two transformers, and four stages: **T001 → T002 → T101 → T102**, callback counts **1/1 → 1/2 → 2/3 → 2/4**, static state **6 → 7 → 8 → 9**. That provides clear empirical evidence of the difference between retransform and redefine under the current Javadoc.

**Official reference documentation (current APIs):**

- [Instrumentation — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [Instrumentation — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [ClassFileTransformer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
- [ClassFileTransformer — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
- [ClassDefinition — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html)
- [UnmodifiableClassException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/UnmodifiableClassException.html)
- [java.lang.instrument package specification / Java agents — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [JVM TI specification — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/jvmti.html)
- [Java Virtual Machine Specification — Class File Format, Java SE 26](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html)
