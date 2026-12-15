# `isModifiableClass` and Checking JVM Capabilities

## 1. The problem: a modifiable class does not mean the JVM is permitted to modify it

Java Instrumentation is the official API in module `java.instrument` enabling a **Java agent** to observe or transform class bytecode at load time or once already loaded. A profiler, coverage tool, monitoring agent, hot-reload tool, or framework may need to verify whether a **specific class** is eligible for retransformation or redefinition. If an agent simply attempts the operation and handles errors haphazardly, it can break startup, miss instrumented classes, or report "success" even when the JVM refused.

`java.lang.instrument.Instrumentation.isModifiableClass(Class<?>)` was introduced in **Java 6** and **remains current in Java SE 26**. The method asks a very specific question: **Does the JVM consider this class eligible to have its definition modified via retransformation or redefinition?** It **does not** answer any of the following:

- Does the agent have the capability to call `retransformClasses`?
- Does the agent have the capability to call `redefineClasses`?
- Is the transformed bytecode valid or within structural change limits?
- Can the agent open packages in JPMS or bypass security boundaries?
- Does a transformer run actually alter behavior?
- Should that class be modified in production?

**Core point per the Oracle Java SE 26 Javadoc:** the result of `isModifiableClass(c)` is **independent** of `isRetransformClassesSupported()` and `isRedefineClassesSupported()`. A JVM can return **`isModifiableClass(MyClass.class) == true`** while the running agent **lacks permission to retransform or redefine**. This is demonstrated via a demo using **two agent JARs with different manifests**, both run on OpenJDK 24 with Java 17 compile target.

### Learning objectives

After this lesson, you will:

1. Understand that `Instrumentation` is supplied to an agent by the JVM via `premain` / `agentmain`, not instantiated freely via a constructor.
2. Accurately understand `isModifiableClass(Class<?>)` and the cases of **primitive**, **array**, **hidden class**, and `null`.
3. Distinguish **class-level eligibility**, **JVM capability**, **agent manifest permission**, and **valid bytecode transformation**.
4. Use `isRetransformClassesSupported()`, `isRedefineClassesSupported()`, and `isNativeMethodPrefixSupported()` in proper context.
5. Know that manifest `Can-Retransform-Classes` and `Can-Redefine-Classes` are flags **requested by the agent** that the JVM may still not support.
6. Understand `ClassFileTransformer`, `addTransformer(transformer, true)`, `retransformClasses`, `redefineClasses`, `ClassDefinition`, and `removeTransformer`.
7. Build a **startup Java agent** with `-javaagent`, compiled/run on JDK 17+ with two manifest profiles.
8. Know why checking `isModifiableClass` is only a **preflight**, not a substitute for handling `UnmodifiableClassException`, `UnsupportedOperationException`, and other classfile errors.
9. Distinguish `isModifiableModule` from `isModifiableClass`, and class visibility/module access from eligibility.
10. Understand that `getAllLoadedClasses()` can contain **hidden classes** and array classes, which **does not mean all of them are modifiable**.
11. Design a capability matrix, behavior tests, fail-closed / graceful degradation, and safe cleanup for modern agents.
12. Never dynamically load agents covertly or transform JDK/system classes in production "just to see".

~~~text
                       JVM runs Java agent
                              |
                      premain(args, inst)
                              |
                              v
                      Instrumentation inst
                              |
          +-------------------+------------------+
          |                   |                  |
          v                   v                  v
 isModifiableClass(c)  isRetransform...   isRedefine...
    (class-level)       (capability)       (capability)
          |                   |                  |
          |          Manifest + JVM       Manifest + JVM
          |                   |                  |
          +-------------------+------------------+
                              |
                  Choose appropriate path:
                              |
           +------------------+-------------------+
           |                                      |
  retransformClasses(c)                  redefineClasses(...)
   + retransform-capable                  + ClassDefinition
     transformer
           |                                      |
           +------------------+-------------------+
                              |
              Bytecode/schema/verification
                    may still fail
                              |
                 record actual outcome
~~~

## 2. Where does `Instrumentation` come from?

### 2.1. API belongs to module `java.instrument`

`Instrumentation` is the interface `java.lang.instrument.Instrumentation` in **module `java.instrument`**. For an application running on the module path that references this API from a named module, declare:

~~~java
module com.example.instrumentation.lab {
    requires java.instrument;
}
~~~

This is a **`module-info.java` snippet**, not a complete runnable module. For the classpath examples in the hands-on lab, you do not need to create `module-info.java`.

### 2.2. The JVM passes `Instrumentation` to the Java agent

~~~java
import java.lang.instrument.Instrumentation;

public final class MyAgent {
    public static void premain(String agentArgs, Instrumentation inst) {
        // The JVM supplied Instrumentation to the agent at startup.
    }
}
~~~

Snippet. When the JVM launches with `-javaagent:agent.jar` and the manifest contains `Premain-Class: MyAgent`, the JVM locates and invokes `premain` before the application's `main`. If agent startup fails critically, the JVM may **refuse to start the application**.

`Instrumentation` **has no public constructor** for an application to call `new Instrumentation()`. Never use reflection, internal APIs, or mocked `Instrumentation` implementations outside the module to circumvent the JVM's provision mechanism.

### 2.3. Startup agents and dynamic agents

Two paths are described by the package specification:

- **Startup:** `Premain-Class` + `-javaagent:agent.jar`; easy to audit/deploy and recommended for examples.
- **Attach while JVM is running (if permitted by implementation):** `Agent-Class` + `agentmain`; depends on runtime/Attach API policy, permissions, and JDK version.

Since JDK 21/JEP 451, dynamic agent loading has been tightened toward **integrity by default**. Per the Java SE 26 package specification, HotSpot uses `-XX:+EnableDynamicAgentLoading` to opt in to dynamic loading in a running JVM. **Never assume attach capability is always enabled**; the examples in this lesson run strictly via startup `-javaagent`, **never attaching** to another process.

### 2.4. The manifest is a required part of the example

~~~text
Manifest-Version: 1.0
Premain-Class: DemoAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true
~~~

This is **sample manifest content**, not Java code. The two `Can-...` lines request capabilities for the agent; having only `Premain-Class` still launches the agent, yet **does not grant retransform/redefine permissions**. The JVM must also actually support those capabilities.

### 2.5. Java agents hold sensitive privileges

An agent can inspect many classes and classfile bytes, alter logic, and measure runtime behavior. Therefore:
- Only deploy agent JARs with verified provenance, signatures/hashes, and code review.
- Never load an arbitrary agent from request input.
- Never inadvertently embed secrets in the manifest or `agentArgs`.
- Never use an agent to disable certificate checks, alter sandboxes, or tamper with integrity.
- When using a monitoring agent, keep transformation scope and sampling bounded.
- Keep demo code separate from production runtimes.

## 3. What does `isModifiableClass(Class<?>)` tell you — and what does it not?

### 3.1. API contract

~~~java
boolean eligible = instrumentation.isModifiableClass(MyService.class);
~~~

This is a **snippet**, where `instrumentation` was supplied by the JVM and `MyService` is an application class. `true` means the JVM considers the class **eligible to be modified by redefinition or retransformation at the class level**. The result **does not depend** on `isRetransformClassesSupported` or `isRedefineClassesSupported`.

Javadoc specifies:
- `isModifiableClass(null)` throws **`NullPointerException`**.
- Primitive classes (e.g., `int.class` / `Integer.TYPE`) are **not modifiable**.
- Array classes (e.g., `String[].class`, `int[].class`) are **not modifiable**.
- Certain other classes may be considered unmodifiable by the JVM/provider; never assume every named class returns `true`.

### 3.2. Two agents on the same class can have different permissions

Suppose on a running JVM:

~~~text
isModifiableClass(Target.class)        = true
isRetransformClassesSupported()         = false
isRedefineClassesSupported()            = false
~~~

This is a **valid combination**. There is no contradiction: the class is eligible by kind to be modified, yet the running agent **was not granted the capability** to perform the operations. The practical demo at the end of this lesson reproduces these exact three values with a capability-disabled manifest.

### 3.3. Why is the method name misleading?

The name `isModifiableClass` sounds like "can be modified right now", whereas it really means:

> "Is class `C` itself eligible in kind for retransformation/redefinition?"

To actually perform an operation, **at least four conditions** are needed:

1. The agent has obtained `Instrumentation` from the JVM.
2. The JVM + agent configuration has the corresponding operation capability.
3. The specific class satisfies `isModifiableClass(C) == true`.
4. The bytecode transformation is valid within JVM TI limits, causing no format/linkage/schema issues.

In addition, security/operational controls and transformation safety apply. Satisfying conditions 1–3 still **does not** guarantee "modification will succeed".

### 3.4. `true` does not mean "anything can be changed"

An ordinary class `Target` returning `true` **does not guarantee** you can:
- arbitrarily add or remove fields/methods;
- change the superclass or implemented interfaces;
- rename fields/methods, or change descriptors or modifiers disallowed by the VM;
- replace a classfile with invalid bytes;
- move application classes into another module;
- alter finality/identity outside JVM TI constraints;
- break classloader linkage or signature constraints;
- see immediate new behavior on active stack frames currently executing the old version.

Supported changes depend on JVM and JVM TI retransform/redefine limits. The demo only **retransforms without changing bytes** and **redefines using original class bytes**, demonstrating capabilities without risking behavioral alteration.

## 4. Three checks that must sit side by side

An agent typically checks:

~~~java
boolean classEligible = inst.isModifiableClass(targetClass);
boolean canRetransform = inst.isRetransformClassesSupported();
boolean canRedefine = inst.isRedefineClassesSupported();
~~~

This is a snippet. Each result has a **distinct scope**:

| Check | Scope | Primary condition | Does not mean |
| --- | --- | --- | --- |
| `isModifiableClass(c)` | Specific class | VM allows modifying this kind of class | Agent has permission to call the operation |
| `isRetransformClassesSupported()` | JVM + agent config | Manifest requested + VM supports retransform | Every class is modifiable |
| `isRedefineClassesSupported()` | JVM + agent config | Manifest requested + VM supports redefine | Any bytecode is valid |
| `isNativeMethodPrefixSupported()` | JVM + agent config | Native prefix capability enabled and supported | Has retransform/redefine permission |
| `isModifiableModule(module)` | Specific module | Module can be modified via `redefineModule` | Classes in the module are necessarily modifiable |

### 4.1. Rule for retransformation

~~~java
if (!inst.isRetransformClassesSupported()) {
    // Report missing capability; do not call addTransformer(t, true).
} else if (!inst.isModifiableClass(Target.class)) {
    // Class is ineligible; do not attempt retransform.
} else {
    inst.retransformClasses(Target.class);
}
~~~

**Snippet**, assuming `Target`/`inst` are declared. When executing, **you must still handle exceptions** because checks do not guarantee success. Never write `if (inst.isModifiableClass(c)) inst.retransformClasses(c)` while omitting the retransform capability check.

### 4.2. Rule for redefinition

~~~java
if (inst.isRedefineClassesSupported()
        && inst.isModifiableClass(Target.class)) {
    inst.redefineClasses(new ClassDefinition(Target.class, replacementBytes));
}
~~~

**Snippet**, where `replacementBytes` is prepared/validated classfile bytes sharing `Target`'s binary name, and `ClassDefinition` belongs to `java.lang.instrument`. Never pass arbitrary bytes from external requests into `redefineClasses`. If you need structural changes (new fields/methods), understand **JVM TI limits** rather than assuming arbitrary hot swap.

### 4.3. Capability and eligibility are independent

| Class eligible? | Agent retransformation supported? | Can call `retransform`? | Conclusion |
| --- | --- | --- | --- |
| `false` | `false` | No | Both layers of conditions are missing |
| `false` | `true` | No | Class cannot be modified even though agent has capability |
| `true` | `false` | No | **Class is eligible, agent lacks capability** |
| `true` | `true` | May attempt; still handle errors | Bytecode/VM constraints may reject |

The same holds for redefinition: combine `isModifiableClass` with `isRedefineClassesSupported`. **There is no "true OR true" logic**: using an operation requires both the capability and the class's eligibility for that operation.

### 4.4. Having redefine permission does not imply retransform permission

A manifest with `Can-Redefine-Classes: true` and `Can-Retransform-Classes: false` creates an agent that can perform redefinition only, and cannot register a retransformation-capable transformer. The two capabilities are **separate choices**: you can enable one, both, or neither.

### 4.5. Test agent flags on the actual JVM

Capability booleans are generally constant within a single JVM instantiation per Javadoc, so you can check and build a capability report in `premain` or at startup. However, never hardcode expected results across every vendor, JVM mode, `jlink` image, managed runtime, or agent config. Test the manifest + running JVM and use only genuinely supported functionality.

## 5. Classes that cannot be modified: primitives, arrays, and hidden classes

### 5.1. Primitives and arrays: deterministic rule

~~~java
boolean a = inst.isModifiableClass(int.class);       // false
boolean b = inst.isModifiableClass(String[].class);  // false
boolean c = inst.isModifiableClass(int[][].class);   // false
~~~

**Snippet**. Primitive and array classes are **not modifiable**, regardless of manifest or JVM retransform/redefine flags. You cannot "change array layout" or "instrument a primitive class" via the Java Instrumentation API.

### 5.2. Hidden classes in modern Java

Java supports **hidden classes**, such as those created by `MethodHandles.Lookup.defineHiddenClass` (official API since Java 15). They are typically used for runtime-generated implementation artifacts and lack a discoverable/resolvable binary name like ordinary classes. Per JVM TI rules, **hidden classes cannot be retransformed or redefined**; on OpenJDK 24 as tested, `inst.isModifiableClass(hiddenClass)` returns `false`.

~~~java
Class<?> hidden = MethodHandles.lookup()
    .defineHiddenClass(templateBytes, true)
    .lookupClass();

boolean hiddenClassFlag = hidden.isHidden();
boolean modifiable = inst.isModifiableClass(hidden);
~~~

**Snippet**, where `templateBytes` must be valid bytes of a class in the same package as the lookup class, with variables/permissions in place. The demo uses `HiddenTemplate.class` as its byte source to avoid needing a bytecode-generation library.

### 5.3. Why does `getAllLoadedClasses` contain hidden classes even though they are unmodifiable?

`Instrumentation.getAllLoadedClasses()` returns **hidden classes/interfaces** and **array classes** per Javadoc, yet `isModifiableClass` can still return `false` for them. **"Currently loaded" differs from "eligible to modify".** Never loop `for (Class<?> c : inst.getAllLoadedClasses()) inst.retransformClasses(c)`: many elements are unmodifiable and may include platform internals.

~~~java
for (Class<?> c : inst.getAllLoadedClasses()) {
    if (!c.isPrimitive() && !c.isArray()
            && !c.isHidden()
            && inst.isModifiableClass(c)) {
        // Still must select allowlisted targets and verify capability.
    }
}
~~~

**Snippet** — do not use this loop to automatically transform every eligible class. It only shows basic filters; you must also scope by package/classloader/module and avoid agents/JDK/system classes outside your target set.

### 5.4. `getInitiatedClasses` differs from `getAllLoadedClasses`

`getInitiatedClasses(loader)` returns classes that `loader` can locate by class name/linkage; it **does not include hidden classes** or arrays with a hidden element type per Java 26 Javadoc. An agent must not infer from a class's absence in `getInitiatedClasses` that it is not loaded. This matters when debugging tooling for frameworks using dynamically generated/hidden classes.

### 5.5. Clear contract for a `null` argument

~~~java
try {
    inst.isModifiableClass(null);
    throw new AssertionError("Expected NullPointerException");
} catch (NullPointerException expected) {
    // Matches the API contract.
}
~~~

**Snippet**. If input comes from dynamic class discovery, check for `null` beforehand and record why it was skipped; never catch `NullPointerException` broadly around an entire pipeline where programming bugs become hard to diagnose.

## 6. How does retransform differ from redefine?

### 6.1. Retransformation: re-running the transformer chain

`retransformClasses(Class<?>... classes)` instructs the JVM to retrieve the original class definition/bytes per contract and apply transformers according to these rules:

1. Starts from initial classfile bytes or the appropriate existing definition bytes.
2. Transformers **already registered as retransformation-incapable** have their prior transformation outputs **reused**, without necessarily re-invoking their `transform` methods.
3. Transformers registered with `canRetransform=true` are called again by the JVM during retransform.
4. The JVM verifies and installs the resulting bytes within class transformation limits.

~~~java
inst.addTransformer(transformer, true);
try {
    inst.retransformClasses(Target.class);
} finally {
    inst.removeTransformer(transformer);
}
~~~

**Snippet**. Check `isRetransformClassesSupported` and `isModifiableClass(Target.class)` first. `transformer` must return valid bytes or **`null`** to leave the classfile unchanged. Cleaning up transformers is good lifecycle practice; even after removal, in-flight `transform` invocations may still run due to concurrent class loading, so transformers must be thread-safe and defensive.

### 6.2. Redefinition: supplying replacement classfile bytes

`redefineClasses(new ClassDefinition(Target.class, bytes))` installs a specific byte array definition, appropriate when replacing a class definition in a controlled manner. When original bytes are already managed and you just want to run/observe the pipeline, `retransform` is usually more appropriate. In the demo, redefinition uses the **exact originally compiled bytes** to verify capability without altering behavior.

### 6.3. Structural changes are restricted

Restrictions may forbid changing:
- method and field names/descriptors;
- modifiers;
- inheritance hierarchy;
- adding/removing fields or methods;
- certain class attributes or references.

Details depend on JVM TI and JDK implementation; never build a schema-changing hot-reload tool assuming Java Instrumentation supports arbitrary edits. `isModifiableClass == true` **does not guarantee** `redefineClasses` with structurally altered bytes will succeed.

### 6.4. Behavior of active stack frames

If a method has active frames running when retransform/redefine occurs, those frames can continue executing **old-version bytecodes**, while new invocations see the new method. Do not expect business semantics to switch atomically across all in-flight requests.

### 6.5. Static state and object instances

Redefinition/retransformation **does not automatically re-run class initializers** and does not reset static variables. Existing objects remain instances of that class. Therefore, hot-swapping code is no substitute for data, object state, or database schema migration.

### 6.6. When a batch fails

Javadoc specifies that when retransform/redefine fails, the batch operation does not install a partial subset in a "best effort" manner. However, an agent with side effects (logging, metrics, external writes) across transformers must still manage them; application-level actions are not rolled back automatically.

## 7. `ClassFileTransformer`: writing it properly in Java 17+

`ClassFileTransformer` defines method signatures tied to Java modules. Java 9+ adds the overload taking `Module module`; the older five-parameter overload still works and receives callbacks via default forwarding. The demo overrides the **five-parameter version** for Java 17 compatibility:

~~~java
ClassFileTransformer transformer = new ClassFileTransformer() {
    @Override
    public byte[] transform(ClassLoader loader, String className,
            Class<?> classBeingRedefined, ProtectionDomain domain,
            byte[] classfileBuffer) {
        if ("CapabilityProbeApp$Target".equals(className)
                && classBeingRedefined == Target.class) {
            calls.incrementAndGet();
        }
        return null; // Do not modify bytes.
    }
};
~~~

This is a **snippet**, requiring imports for `java.lang.instrument.ClassFileTransformer`, `java.security.ProtectionDomain`, and `java.util.concurrent.atomic.AtomicInteger`; `calls` and `Target` are defined in the complete program.

### 7.1. Why return `null`?

Per the contract, returning `null` tells the JVM **no change was made**. It does not reject loading the class or indicate callback failure. Here we only count callbacks on the target class during retransformation without generating risky patched bytecode.

### 7.2. What is `classBeingRedefined` for?

During initial class loading, `classBeingRedefined` is typically `null`. During retransform/redefine of an existing class, the JVM passes the specific `Class` reference. The demo checks both the binary/internal class name `CapabilityProbeApp$Target` and `Target.class` reference equality to avoid counting unrelated classes.

### 7.3. Method with `Module` from Java 9

~~~java
@Override
public byte[] transform(Module module, ClassLoader loader,
        String className, Class<?> classBeingRedefined,
        ProtectionDomain domain, byte[] classfileBuffer) {
    return null;
}
~~~

This is a **snippet** for overriding the six-parameter version in a custom transformer. It gives the agent module context, yet **does not automatically open private packages**. In Java 17+, the interface provides `default` implementations, so do not assume it is a functional interface and write a lambda without checking the actual API. The demo uses anonymous classes, which compiled and ran cleanly.

### 7.4. `canRetransform` flag is set at registration

~~~java
inst.addTransformer(transformer);        // Not retransformation-capable.
inst.addTransformer(transformer2, true); // Requests retransformation capability.
~~~

Illustrative lines only. The second line can throw **`UnsupportedOperationException`** when the agent/JVM lacks capability, regardless of `isModifiableClass(Target.class)` being `true`. If a transformer does not need retransformation, do not pass `true` just "in case".

### 7.5. Callbacks can execute concurrently in practice

JVM class loading/retransformation can invoke transformers on multiple threads. Callbacks should be fast, thread-safe, free of recursion/classloading cycles, and avoid APIs that deadlock during transform. An agent counting class transformations can use `AtomicInteger` or bounded counters rather than logging every class in production.

## 8. Java 17+ lab: two agent JARs, two capability modes

This lab requires no libraries outside the JDK. It consists of three Java files:
1. **`DemoAgent.java`**: startup agent receiving `Instrumentation` in `premain`.
2. **`HiddenTemplate.java`**: small class used to define a hidden class in the test.
3. **`CapabilityProbeApp.java`**: tests the capability matrix, class eligibility, hidden/array/primitive classes, transformer callbacks, and retransform/redefine operations.

We build **two agent JARs from the same `DemoAgent.class`**, differing only in their **manifests**:
- `agent-enabled.jar` requests `Can-Retransform-Classes: true` and `Can-Redefine-Classes: true`.
- `agent-disabled.jar` sets both to `false`.

Both launch via **`-javaagent`**, without dynamic attach. On the tested **OpenJDK 24**, the application's `Target` is **modifiable in both runs**, yet the disabled run **is denied retransform/redefine**. That is the central distinction of this lesson.

**Environment scope:** code compiles with `--release 17`; exact stdout was verified on OpenJDK 24. On a JDK/vendor that does not support a capability, the program's assertions may intentionally report FAIL; that **detects environment differences**, rather than justifying enabling JVM internals or altering manifests blindly.

### 8.1. `DemoAgent.java`

~~~java
import java.lang.instrument.Instrumentation;

public final class DemoAgent {
    private static volatile Instrumentation instrumentation;

    public static void premain(String args, Instrumentation inst) {
        instrumentation = inst;
        System.out.println("agent-premain=true");
    }

    public static Instrumentation requireInstrumentation() {
        Instrumentation result = instrumentation;
        if (result == null) {
            throw new IllegalStateException("Run with -javaagent");
        }
        return result;
    }
}
~~~

**Explanation:** The JVM invokes `premain` before application `main`, storing the supplied reference in a `static volatile` field. `volatile` provides publication semantics across threads. Storing the reference here is for educational inspection; production agents design proper lifecycle/configuration boundaries and never expose `Instrumentation` indiscriminately to untrusted code.

### 8.2. `HiddenTemplate.java`

~~~java
public final class HiddenTemplate {
    public static int number() {
        return 7;
    }
}
~~~

**Explanation:** This serves as the bytecode source for `MethodHandles.lookup().defineHiddenClass`. It contains no instrumentation logic and avoids requiring classfile-generation tools; `getResourceAsStream("/HiddenTemplate.class")` reads the compiled bytes from the classpath. The hidden class is created solely to test `Class.isHidden` and `isModifiableClass`.

### 8.3. `CapabilityProbeApp.java`

~~~java
import java.io.InputStream;
import java.lang.instrument.*;
import java.lang.invoke.MethodHandles;
import java.security.ProtectionDomain;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicInteger;

public final class CapabilityProbeApp {
    static final class Target {
        static String message() {
            return "unchanged";
        }
    }

    static void check(boolean okay, String reason) {
        if (!okay) throw new AssertionError(reason);
    }

    static byte[] originalBytes(String resource) throws Exception {
        try (InputStream in = CapabilityProbeApp.class.getResourceAsStream(resource)) {
            if (in == null) throw new IllegalStateException("Missing: " + resource);
            return in.readAllBytes();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1 || !Arrays.asList("enabled", "disabled").contains(args[0])) {
            throw new IllegalArgumentException("Usage: CapabilityProbeApp enabled|disabled");
        }
        boolean expectedEnabled = args[0].equals("enabled");
        Instrumentation inst = DemoAgent.requireInstrumentation();
        boolean retransformation = inst.isRetransformClassesSupported();
        boolean redefinition = inst.isRedefineClassesSupported();
        boolean targetModifiable = inst.isModifiableClass(Target.class);
        boolean primitiveModifiable = inst.isModifiableClass(int.class);
        boolean arrayModifiable = inst.isModifiableClass(String[].class);
        Class<?> hidden = MethodHandles.lookup()
                .defineHiddenClass(originalBytes("/HiddenTemplate.class"), true)
                .lookupClass();
        boolean hiddenModifiable = inst.isModifiableClass(hidden);
        boolean loadedHidden = Arrays.asList(inst.getAllLoadedClasses()).contains(hidden);
        boolean nullRejected = false;
        try {
            inst.isModifiableClass(null);
        } catch (NullPointerException expected) {
            nullRejected = true;
        }

        check(retransformation == expectedEnabled, "manifest retransformation");
        check(redefinition == expectedEnabled, "manifest redefinition");
        check(targetModifiable, "ordinary class should be modifiable on this JVM");
        check(!primitiveModifiable && !arrayModifiable, "primitives/arrays");
        check(hidden.isHidden() && !hiddenModifiable, "hidden class");
        check(loadedHidden, "all-loaded should include hidden");
        check(nullRejected, "null must fail");

        System.out.println("mode=" + args[0]);
        System.out.println("can-retransform=" + retransformation);
        System.out.println("can-redefine=" + redefinition);
        System.out.println("target-modifiable=" + targetModifiable);
        System.out.println("primitive-modifiable=" + primitiveModifiable);
        System.out.println("array-modifiable=" + arrayModifiable);
        System.out.println("hidden-is-hidden=" + hidden.isHidden());
        System.out.println("hidden-modifiable=" + hiddenModifiable);
        System.out.println("all-loaded-includes-hidden=" + loadedHidden);
        System.out.println("null-class-rejected=" + nullRejected);

        byte[] bytes = originalBytes("/CapabilityProbeApp$Target.class");
        if (retransformation && redefinition && targetModifiable) {
            AtomicInteger calls = new AtomicInteger();
            ClassFileTransformer transformer = new ClassFileTransformer() {
                @Override
                public byte[] transform(ClassLoader loader, String className,
                        Class<?> classBeingRedefined, ProtectionDomain domain,
                        byte[] classfileBuffer) {
                    if ("CapabilityProbeApp$Target".equals(className)
                            && classBeingRedefined == Target.class) {
                        calls.incrementAndGet();
                    }
                    return null;
                }
            };
            inst.addTransformer(transformer, true);
            try {
                inst.retransformClasses(Target.class);
            } finally {
                check(inst.removeTransformer(transformer), "remove transformer");
            }
            check(calls.get() >= 1, "transform callback not invoked");
            inst.redefineClasses(new ClassDefinition(Target.class, bytes));
            check("unchanged".equals(Target.message()), "unexpected method change");
            System.out.println("retransform-callback-observed=true");
            System.out.println("retransform-done=true");
            System.out.println("redefine-done=true");
            System.out.println("target-method-preserved=true");
        } else {
            boolean addRejected = false;
            try {
                inst.addTransformer(new ClassFileTransformer() { }, true);
            } catch (UnsupportedOperationException expected) {
                addRejected = true;
            }
            boolean retransformRejected = false;
            try {
                inst.retransformClasses(Target.class);
            } catch (UnsupportedOperationException expected) {
                retransformRejected = true;
            }
            boolean redefineRejected = false;
            try {
                inst.redefineClasses(new ClassDefinition(Target.class, bytes));
            } catch (UnsupportedOperationException expected) {
                redefineRejected = true;
            }
            check(addRejected && retransformRejected && redefineRejected,
                    "missing capability must reject operations");
            check("unchanged".equals(Target.message()), "method should not change");
            System.out.println("add-retransform-transformer-rejected=" + addRejected);
            System.out.println("retransform-rejected=" + retransformRejected);
            System.out.println("redefine-rejected=" + redefineRejected);
            System.out.println("target-method-preserved=true");
        }
        System.out.println("tests=PASS");
    }
}
~~~

**Code explanation:** `Target.message()` returns `"unchanged"`. The `enabled` branch registers a retransform-capable transformer whose callback counts the target class and returns `null` (no byte edits); it then redefines with the original bytes. The `disabled` branch **intentionally tries all three ungranted operations** in an isolated test to assert `UnsupportedOperationException`. In production, **never try operations to provoke exceptions as capability discovery**: use capability checks and handle errors per policy.

### 8.4. Two manifest files

**enabled.mf:**

~~~text
Manifest-Version: 1.0
Premain-Class: DemoAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true
~~~

**disabled.mf:**

~~~text
Manifest-Version: 1.0
Premain-Class: DemoAgent
Can-Retransform-Classes: false
Can-Redefine-Classes: false
~~~

Save both manifest files with **a trailing blank line** so the JAR parser reads all main attributes. `Can-...` are agent requests; if the JVM does not support a capability, `is...Supported()` can still return `false` even when the manifest says `true`.

### 8.5. Compile and package with JDK tools

In bash/Linux/macOS, inside the folder containing the three Java files and two manifests:

~~~bash
mkdir -p classes
javac -encoding UTF-8 --release 17 -d classes DemoAgent.java HiddenTemplate.java CapabilityProbeApp.java
jar --create --file agent-enabled.jar --manifest enabled.mf -C classes DemoAgent.class
jar --create --file agent-disabled.jar --manifest disabled.mf -C classes DemoAgent.class
java -javaagent:agent-enabled.jar -cp classes CapabilityProbeApp enabled
java -javaagent:agent-disabled.jar -cp classes CapabilityProbeApp disabled
~~~

In **PowerShell**:

~~~powershell
New-Item -ItemType Directory -Force -Path classes | Out-Null
javac -encoding UTF-8 --release 17 -d classes DemoAgent.java HiddenTemplate.java CapabilityProbeApp.java
jar --create --file agent-enabled.jar --manifest enabled.mf -C classes DemoAgent.class
jar --create --file agent-disabled.jar --manifest disabled.mf -C classes DemoAgent.class
java "-javaagent:agent-enabled.jar" -cp classes CapabilityProbeApp enabled
java "-javaagent:agent-disabled.jar" -cp classes CapabilityProbeApp disabled
~~~

**Technical note:** The JVM loads the agent class from the JAR at startup. The application can reference `DemoAgent` because compiled `DemoAgent.class` is also in `-cp classes` for this example. Both JARs package **only** the agent class, not application business classes. Use `jar --create --manifest` (JDK 17+) and check manifest paths. On both platforms, create the manifest files **before running the JAR build commands**. No external network or third-party dependencies needed.

### 8.6. Exact stdout — capability enabled

Run on **OpenJDK 24**, compile target **Java 17**:

~~~text
agent-premain=true
mode=enabled
can-retransform=true
can-redefine=true
target-modifiable=true
primitive-modifiable=false
array-modifiable=false
hidden-is-hidden=true
hidden-modifiable=false
all-loaded-includes-hidden=true
null-class-rejected=true
retransform-callback-observed=true
retransform-done=true
redefine-done=true
target-method-preserved=true
tests=PASS
~~~

This is an **actual test run**; do not interpret it as a guarantee that future vendors/JVMs return identical flags, especially `target-modifiable` or `Can-...Supported` on other runtimes.

### 8.7. Exact stdout — capability disabled

~~~text
agent-premain=true
mode=disabled
can-retransform=false
can-redefine=false
target-modifiable=true
primitive-modifiable=false
array-modifiable=false
hidden-is-hidden=true
hidden-modifiable=false
all-loaded-includes-hidden=true
null-class-rejected=true
add-retransform-transformer-rejected=true
retransform-rejected=true
redefine-rejected=true
target-method-preserved=true
tests=PASS
~~~

**Key outcome:** **`target-modifiable=true` in both runs**, yet with the disabled manifest, `retransformClasses`, `redefineClasses`, and `addTransformer(t, true)` were all rejected. This directly matches the Javadoc: class-level eligibility **is not** determined by agent permissions.

### 8.8. Reading each output group

| Output | What is proven |
| --- | --- |
| `agent-premain=true` | JVM invoked the agent at startup |
| `can-retransform/can-redefine` | Effective capability of JVM + manifest profile |
| `target-modifiable=true` | Ordinary `Target` is eligible on OpenJDK 24 in both runs |
| `primitive-modifiable=false` | `int.class` cannot be modified |
| `array-modifiable=false` | `String[].class` cannot be modified |
| `hidden-is-hidden=true` | Class created via `defineHiddenClass` is genuinely hidden |
| `hidden-modifiable=false` | Hidden class cannot be retransformed/redefined on test JVM |
| `all-loaded-includes-hidden=true` | `getAllLoadedClasses` can list hidden classes without implying modifiability |
| `null-class-rejected=true` | `isModifiableClass(null)` throws NPE |
| `retransform-callback-observed=true` | Capable transformer received callback for `Target` |
| `redefine-done=true` | `redefineClasses` with original bytes succeeds when capable |
| `target-method-preserved=true` | Demo left method behavior unchanged |
| `...-rejected=true` | Agent lacking capability is properly rejected |
| `tests=PASS` | All assertions in this fixture passed |

### 8.9. This lesson does not alter business bytecode

The goal is **capability verification**. The transformer returns `null`, and redefinition uses the exact compiled bytes without injecting bytecode. Do not use this file as a production agent template to modify systems under live traffic; use it to understand contracts and required checks.

### 8.10. Why does the test need two agent JARs?

If you only ran an enabled manifest, you would see `modifiable=true` and `canRetransform=true` and easily misattribute a direct causal link between them. Changing **only the capability manifest** while holding class, JVM, and source constant proves independence: `modifiable` stays `true` in the disabled profile while operation permissions change. This is a **controlled experiment**, not speculative theory.

## 9. `false` results and exceptions that must be distinguished

### 9.1. `isModifiableClass` returns `false`

This is a class-level outcome, e.g., primitive, array, hidden, or JVM-specific classes. Do not call retransform/redefine anyway "on the off chance it works" in production. If the class is mandatory for a feature, report an unsupported target; if optional, skip with a reason.

### 9.2. `isRetransformClassesSupported` returns `false`

This reflects JVM configuration capability **for the agent**. `addTransformer(t, true)` and `retransformClasses(...)` can throw `UnsupportedOperationException`. Changing `isModifiableClass` cannot synthesize this capability. You must update the manifest/deployment (if approved) or choose another instrumentation mode.

### 9.3. `isRedefineClassesSupported` returns `false`

`redefineClasses(...)` throws `UnsupportedOperationException` even when the class is eligible. For redefinition, the JVM must support it and the agent manifest must request `Can-Redefine-Classes: true`, alongside classfile limits.

### 9.4. `UnmodifiableClassException`

`retransformClasses` and `redefineClasses` can throw `UnmodifiableClassException` when a specific class **cannot be modified**. Preflighting `isModifiableClass(c) == false` avoids attempting known unsupported targets, yet real operations must still handle exceptions; runtime support can depend on the JVM and individual class.

### 9.5. `UnsupportedOperationException`

May occur because:
- The agent/JVM disallows retransform/redefine.
- `addTransformer(transformer, true)` was called when unsupported.
- Transformation attempted classfile structural changes forbidden by the VM.

The same exception class can reflect different causes; log operation name, manifest profile, capability booleans, class identity, and error context instead of printing a generic `"not supported"`.

### 9.6. `ClassFormatError` and `LinkageError`

Even when capabilities are `true`, new classfile bytes may:
- be malformed;
- fail to match the binary class name;
- use a classfile version unsupported by the JVM;
- contain circularities/linkage errors;
- violate verification/constraints.

Never catch `Throwable` broadly and pretend instrumentation succeeded. For startup agents, failures along transformation paths require controlled handling: depending on the app, **fail startup** if security instrumentation is mandatory, or **degrade/log clearly** if profiling is optional. Never tweak bytecode arbitrarily to bypass the verifier.

### 9.7. `NullPointerException` when passing `null`

`isModifiableClass(null)` throws NPE, indicating a caller bug or missing input validation. Never use `null` as a sentinel for "unmodifiable class"; keep **unresolved class** distinct from **resolved but unmodifiable class**.

## 10. Four check layers to include in agent design

A production pipeline typically separates:

**Layer 1 — Agent environment:**
- JDK version/vendor/protocol module options;
- agent loaded via `premain`;
- JAR manifest contains the right capabilities;
- `Instrumentation` instance obtained;
- trusted-agent policy enforced.

**Layer 2 — Operation capability:**
- `isRetransformClassesSupported`;
- `isRedefineClassesSupported`;
- `isNativeMethodPrefixSupported` only if the agent genuinely uses native prefixes;
- `isModifiableModule` if module relationships must change.

**Layer 3 — Target class eligibility:**
- class already loaded or loading at a transformable point;
- not primitive/array/hidden;
- `isModifiableClass(c)` is `true`;
- module/package/classloader allowlist;
- does not instrument agent classes or JDK internals unless approved.

**Layer 4 — Operation and validation:**
- valid classfile transformation;
- callbacks actually ran when expected;
- verification/linkage/installation succeeded;
- no unintended behavior changes;
- post-deployment performance/baseline comparison.

Do not write a single boolean method `supportsInstrumentation()` and use it in place of individual checks. An agent may **load-time transform** classes without retransformation capability, or a **modifiable class** may be paired with a disallowed operation.

### 10.1. Sample capability report structure

~~~text
agentLoaded=true
javaRuntimeVersion=...
jvmVendor=...
retransformSupported=true|false
redefineSupported=true|false
nativeMethodPrefixSupported=true|false
targetClass=com.example.service.Worker
targetClassLoader=...
targetModule=...
targetModifiable=true|false
targetIsHidden=false
targetIsArray=false
operation=retransform|redefine|load-time-only
decision=allow|skip|reject
reason=...
~~~

This is a **report schema example**, not demo stdout. Never fabricate actual runtime values or log user/classpath secrets; classloader/module details can be sensitive.

### 10.2. Do not use `getAllLoadedClasses` as a target allowlist

An agent inspecting loaded classes should use **explicit target packages/classes**; `getAllLoadedClasses` can return thousands of classes, including hidden, array, and platform classes. Never iterate and retransform all of them. To instrument application classes, filter by classloader/module/class name and avoid recursion and bootstrap internals.

### 10.3. Already-loaded classes vs. newly loaded classes

If retransform capability is absent while the agent can register a non-retransform transformer via `addTransformer(t)`, the agent can process **future class definitions**. However, already-loaded classes will not "re-run transformation" merely by registering a new transformer. If a feature requires instrumenting already-loaded classes, it must require the corresponding capability or document the limitation.

### 10.4. Different operations degrade differently

- Optional profiling: may skip the class and record a clear coverage gap.
- Mandatory security agent: missing capability/target class should fail startup closed per policy.
- Developer hot-reload tool: report unsupported method/class edits instead of pretending code updated.
- Observability: choose JFR/metrics/tracing rather than trying to instrument JDK internals when capabilities are missing.

## 11. Named modules and `isModifiableModule`

### 11.1. `isModifiableModule` is a separate check

`Instrumentation.isModifiableModule(Module module)` checks whether the **module graph** can be modified via `redefineModule(...)`, such as opening/exporting packages or adding reads per API rules. It **does not** indicate whether classes inside that module are modifiable.

~~~java
Module module = Target.class.getModule();
boolean moduleEditable = inst.isModifiableModule(module);
boolean classEditable = inst.isModifiableClass(Target.class);
~~~

**Snippet**. The two results have different scopes. A module may permit opening a package while a specific class remains unmodifiable; conversely, a class may be modifiable while module access for an instrumentation helper is still incomplete.

### 11.2. Do not use `redefineModule` to break encapsulation arbitrarily

`redefineModule` can add module reads/exports/opens; it is not an off switch for all JVM protections. Opening internal packages widens access privileges; do so only inside trusted, security-reviewed agents. Using `--add-opens=ALL-UNNAMED` indiscriminately just to make a lab compile is not recommended.

### 11.3. `ClassLoader` identity matters too

Two classes with the same binary name defined by **two different `ClassLoader`s** are two distinct runtime classes. An agent filtering solely by `className` can accidentally transform a plugin's, test sandbox's, or other tenant's implementation. To be safe, combine package/classloader/module/`ProtectionDomain` checks and target only clearly owned classes.

### 11.4. Hidden classes and framework-generated code

A framework can generate hidden classes/lambdas/runtime implementations. `getAllLoadedClasses` can list them, yet they cannot be modified. To instrument framework-generated behavior, target **ordinary parent/entry classes** or official load-time hooks rather than trying to make hidden classes modifiable.

## 12. Limits and risks when writing new bytecode

### 12.1. "Modifiable class" does not prove a transformation is valid

Code instrumentation may inject bytecodes to measure latency, yet can cause:
- verifier failures;
- invalid stack map frames;
- method size exceeding limits;
- performance overhead;
- deadlocks when instrumentation calls back into instrumented code;
- classloading circularities;
- incompatibility with other agents;
- altered timing introducing heisenbugs.

Therefore test with a no-op transformer first as in the demo, then introduce real transformers under test isolation and a regression suite.

### 12.2. Do not instrument arbitrary library classes

An agent can severely slow down or crash an application if it instruments:
- class loading infrastructure;
- the agent/helper classes themselves;
- concurrency primitives / GC-sensitive paths;
- restricted JVM classes with complex module/package access;
- classes already instrumented by third-party agents.

Never treat `isModifiableClass(String.class) == true` (if the JVM returns that) as advice to "patch `java.lang.String`". Use only a designed allowlist.

### 12.3. Transformer ordering and removal

Multiple transformers may coexist; retransformation has distinct reapply/re-execution rules for capable vs. non-capable transformers. `removeTransformer(t)` **does not** guarantee currently running callbacks cancel immediately: the docs allow concurrent calls to arrive after removal. Ensure transformers are thread-safe and do not hold references that leak classloaders.

### 12.4. Timing of redefinition and active frames

A method actively running on a thread can continue executing old bytecodes after redefinition; the new method takes effect on subsequent calls. Therefore, never deploy a security hotfix assuming in-flight requests switch immediately. Pair with controlled deployment, synchronization, rollback, and service-level validation.

## 13. Troubleshooting by symptom

| Signal / error | Likely explanation | Resolution |
| --- | --- | --- |
| Agent has no `Instrumentation` | Not launched via `-javaagent`; bad manifest | Check JAR manifest / startup command |
| `premain` is not called | JVM did not load agent or startup failed | Check `Premain-Class`, classpath, stderr |
| `isModifiableClass(int.class)==false` | Primitives are not modifiable | Do not try to modify primitives |
| `isModifiableClass(String[].class)==false` | Arrays are not modifiable | Do not target array classes |
| Hidden class `modifiable=false` | Hidden classes cannot be retransformed/redefined | Instrument host/ordinary classes or load-time path |
| `Target modifiable=true`, `retransform=false` | Class eligible but lacks capability | Manifest + JVM support; do not try retransform |
| `addTransformer(t, true)` UOE | `Can-Retransform-Classes` missing or VM unsupported | Check capability; use non-retransform transformer if sufficient |
| `retransformClasses` UOE | Operation or requested change unsupported | Check supported flag and transformer output |
| `redefineClasses` UOE | Operation or schema update unsupported | Check manifest/VM bytecode limits |
| `UnmodifiableClassException` | Target class is not modifiable | Skip/reject class; do not retry blindly |
| `ClassFormatError` | Transformer emitted corrupted bytes | Validate instrumentation bytecode |
| `NoClassDefFoundError` | New bytes have wrong binary class name | Use matching compiled class definition |
| `UnsupportedClassVersionError` | Classfile exceeds JVM target | Compile with matching `--release` |
| `ClassCircularityError` | Class-loading cycle | Fix transformer dependencies/ordering |
| `LinkageError` | Linkage/verification issue | Reproduce in isolated JVM; inspect affected classloader |
| `NullPointerException` in `isModifiableClass` | Passed `null` class | Validate resolved target |
| `isModifiableModule` `true` yet class `false` | Module and class are distinct concepts | Check both separately |
| Hidden class appears in `getAllLoadedClasses` | Loaded != modifiable | Filter `Class.isHidden` and capability |
| Transformer callback missed on retransform | Registered as non-capable, or wrong filter | Check `addTransformer(t, true)`, support, and target |
| Callback count higher than expected | Concurrency/other events/classloads | Use stable counters; filter exact identity |
| JVM runs yet code unchanged after redefine | Redefine used original bytes or old active frames | Check expected classfile bytes and scope |
| Dynamic Java agent warned/blocked | Integrity-by-default / Attach policy | Prefer startup `-javaagent`, admin-configured |
| Multiple agents conflict | Competing transformers, order/races | Scoping, transformer ownership, regression tests |
| Module access failure | Named module encapsulation | Open exact packages only when approved |

### 13.1. Do not use exceptions as primary capability discovery

A helper can call `isModifiableClass`, `isRetransformClassesSupported`, and `isRedefineClassesSupported` beforehand. Still, actual errors from `retransformClasses`/`redefineClasses` must be caught or propagated. **Preflight avoids foreseeable errors; exceptions are final operational evidence** — do not invert this into "just try calling it to see if it works".

### 13.2. Startup fail-fast or skip?

If instrumentation is mandatory to enforce a security or tracing contract, a missing capability must **fail startup with a clear error**. If instrumentation only adds optional profiling, it can degrade by skipping with metrics/health signals. Never report `"success=true"` when target coverage is missing.

### 13.3. When `modifiable=false` and there is no alternative

Do not try to bypass the JVM with reflection or private native access. Report class name/module/classloader, class kind (primitive/array/hidden), capabilities, and reason; if the business needs to observe behavior, evaluate JFR/management APIs or instrumentation at a supported entry point.

## 14. QA checklist for agents before production

| Check | Expected outcome |
| --- | --- |
| Manifest has `Premain-Class` | JVM calls `premain` at startup |
| Startup agent is trusted | Source/JAR hash/permissions verified |
| `Can-Retransform-Classes: true` + JVM support | `isRetransformClassesSupported() == true` |
| `Can-Retransform-Classes: false` | Capability can be `false` even though `Target` is modifiable |
| `Can-Redefine-Classes: true` + JVM support | `isRedefineClassesSupported() == true` |
| `Can-Redefine-Classes: false` | `redefine` operation is rejected |
| Ordinary `Target` on test JVM | `isModifiableClass` measured, not inferred from flags |
| Primitive class | `false` |
| Array class | `false` |
| Hidden class | `false` on test JVM and per JVMTI constraints |
| `null` argument | NPE |
| `getAllLoadedClasses` | May contain hidden/array classes |
| `getInitiatedClasses` | Does not contain hidden classes |
| `addTransformer(t, true)` when unsupported | UOE |
| `retransformClasses` when unsupported | UOE |
| `redefineClasses` when unsupported | UOE |
| `addTransformer(t, true)` when supported | Transformer registration succeeds |
| `retransformClasses` valid target | Callback observed |
| Transformer returns `null` | Class bytes remain unchanged |
| `removeTransformer` | Ends registration; handles late callbacks |
| `redefineClasses` with original bytes | Operation succeeds when supported |
| Method behavior after demo | Unchanged |
| Class with changed schema | Unsupported errors handled without deploy surprises |
| Module/package access | Not widened arbitrarily |
| ClassLoader filtering | Avoids classes in wrong module/loader |
| Enabled vs. disabled manifests | Prints distinct capability matrices |
| JDK 17/21/26 vendor variations | Tested in actual target JVM |
| Build reproducibility | Agent JAR/manifest and classfile source traceable |
| CI startup errors | Fail clearly without swallowing stderr |
| Dynamic attach policy | Not assumed always enabled |
| Security review | Agent leaks no secrets; no arbitrary remote code injection |
| Performance | Transformer overhead and classloading latency measured |
| Cleanup | Transformers/resources do not leak |
| Observability | Capability report and skip reasons complete |
| Rollback | Mechanism to disable agent / roll back version |
| Production scope | Only allowlisted classes instrumented |

### 14.1. Negative tests, not just positive tests

A test that only runs `agent-enabled.jar` and asserts retransform succeeded **does not prove** the code handles missing permissions properly. That is why this lesson also runs `agent-disabled.jar` and asserts:
- target stays modifiable;
- capability booleans are `false`;
- `addTransformer(t, true)` is rejected;
- retransform is rejected;
- redefine is rejected.

This directly verifies the **independence** of `isModifiableClass` from configuration-level capabilities.

### 14.2. Never use a production app as a test harness

This demo builds and runs in a temporary directory with separate agent JARs, leaving the repository untouched. Production instrumentation can impact the entire JVM, requiring integration tests, separate staging, feature/rollback controls, a performance baseline, and enabling only after security review.

## 15. Self-assessment questions

**1.** Which Java version introduced `Instrumentation.isModifiableClass(Class<?>)`, and is it still in use?

**Answer:** Java 6, and it remains in Java SE 26; it queries class eligibility for retransformation/redefinition.

**2.** Does `isModifiableClass(Target.class) == true` guarantee `retransformClasses(Target.class)` succeeds?

**Answer:** No. You also need retransformation capability, a valid target, and valid bytecode within JVM restrictions.

**3.** Is the result of `isModifiableClass` determined by `isRetransformClassesSupported`?

**Answer:** No; Javadoc confirms they are independent.

**4.** Why does the disabled agent still show `target-modifiable=true`?

**Answer:** The target class is eligible per the JVM, yet the agent lacks retransform/redefine capabilities because the manifest set them to `false`.

**5.** Are primitive classes modifiable?

**Answer:** No, e.g., `int.class`.

**6.** Are array classes modifiable?

**Answer:** No, e.g., `String[].class`.

**7.** Can a hidden class appear in `getAllLoadedClasses` even though it is unmodifiable?

**Answer:** Yes. Loaded-class enumeration and modifiability are separate concepts.

**8.** Does `getInitiatedClasses` include hidden classes?

**Answer:** No, per Javadoc, because hidden classes cannot be discovered by name through a classloader.

**9.** Does `isModifiableClass(null)` return `false` or throw an exception?

**Answer:** It throws `NullPointerException`.

**10.** Where does an agent request retransformation capability?

**Answer:** Manifest `Can-Retransform-Classes: true`, and the JVM must support it.

**11.** What if the manifest says `true` yet the JVM lacks support?

**Answer:** `isRetransformClassesSupported()` still returns `false`; the operation must not be called.

**12.** Can you call `addTransformer(t, true)` when retransform capability is `false`?

**Answer:** No; it can throw `UnsupportedOperationException`.

**13.** What does returning `null` from a transformer mean?

**Answer:** Do not change the classfile bytes in that callback; it is not a load failure.

**14.** How do retransform and redefine differ?

**Answer:** Retransform runs/reapplies the transformer pipeline on an existing definition; redefine supplies replacement classfile bytes via `ClassDefinition`.

**15.** Why did the demo redefine with original bytes?

**Answer:** To verify redefinition permissions without changing business behavior.

**16.** Can `isModifiableModule` substitute for `isModifiableClass`?

**Answer:** No; module-level graph edits differ from class bytecode eligibility.

**17.** Should you retransform every class in `getAllLoadedClasses()`?

**Answer:** No. It includes primitives/arrays/hidden/platform classes, security/performance risks, and out-of-allowlist targets.

**18.** Why must `Target.class` loaded in two different classloaders be handled distinctly?

**Answer:** Same binary name does not mean same runtime class; you must filter by loader/module.

**19.** How should an agent be launched?

**Answer:** As a controlled startup agent via `-javaagent`; the demo uses this approach without dynamic attach.

**20.** Can an agent with retransform permission freely add methods to a loaded class?

**Answer:** Not guaranteed. JVM TI/hot swap enforces structural limitations.

**21.** If preflight is `true` yet runtime throws `UnmodifiableClassException`, should you catch it and report success?

**Answer:** No. Record the failure reason and skip/reject per policy; never hide errors.

**22.** Why clean up with `removeTransformer`?

**Answer:** To unregister callbacks when no longer needed, reducing overhead/leaks; still code defensively against concurrent callbacks.

**23.** In Java 17, should you always write `ClassFileTransformer` as a lambda?

**Answer:** Do not assume it is a functional interface; the example uses an anonymous class overriding the method so it compiles and runs properly.

**24.** Can a production agent leak secrets?

**Answer:** Yes; it runs with sensitive privileges and requires trust, code review, target scoping, and controlled logging and deployment.

### Practice exercises

1. Run both enabled and disabled manifests and explain why `Target`'s modifiability stays unchanged.
2. Replace `Target.class` with `int.class` and confirm `modifiable=false`.
3. Replace with `String[].class` and assert `false`.
4. Define a hidden class from `HiddenTemplate.class`, then check `isHidden()` and `isModifiableClass`.
5. Call `isModifiableClass(null)` in an isolated test and verify NPE.
6. Test a manifest with only `Can-Retransform-Classes: true` and `Can-Redefine-Classes: false`; inspect the capability matrix.
7. Test a manifest with only redefine `true` and retransform `false`; do not call `addTransformer(t, true)`.
8. Omit `Premain-Class` in a test JAR and observe the startup error (never on a production JVM).
9. Register a retransformation-capable transformer and count callbacks on the exact `Target` class.
10. Change the `null`-returning transformer to compute the SHA-256 of the bytes and still return `null` without mutating bytes.
11. Call `removeTransformer` in a `finally` block and test its lifecycle.
12. Query `getAllLoadedClasses()` and tally primitive/array/hidden/non-modifiable counts on the target JVM without transforming them.
13. Compare `getInitiatedClasses(ClassLoader)` against `getAllLoadedClasses` when a hidden class is present.
14. Switch the target check to a JDK class (**read-only check**) and explain why arbitrary instrumentation is unwise.
15. Call `isModifiableModule(Target.class.getModule())` and `isModifiableClass(Target.class)` and compare their scopes.
16. Place a target class in a named module and design minimal module access rules without opening all packages.
17. Write a `CapabilityDecision` record wrapper capturing supported/eligible/operation/skip reason.
18. Write an integration test verifying that on missing capability, the agent reports unsupported rather than invoking the operation.
19. Write a test checking that the disabled agent's `addTransformer(t, true)` throws `UnsupportedOperationException`.
20. Test redefining with original bytes and ensure method output remains unchanged.
21. Read JVM TI restrictions and list why adding/removing methods is not a normal supported hot swap.
22. Run on JDK 17 and JDK 21/26 if available, comparing outputs per actual vendor/config without hardcoding booleans.
23. Measure agent startup overhead when filtering by package allowlist vs. a no-op.
24. Design JAR trust/signature/hash review and canary rollout for a production agent.
25. Write a runbook for when an instrumentation agent triggers `ClassFormatError` or `LinkageError`: disable/rollback, investigate transformer, never accept partial coverage blindly.
26. Identify a use case better served by JFR/JMX than modifying already-loaded bytecode.
27. Explain why dynamic attach requires separate policy and why startup `-javaagent` is convenient for testing.
28. Write a negative test attempting to redefine an array class in a separate test process; handle `UnmodifiableClassException` without crashing CI.
29. Create two custom classloaders loading the same binary name and observe distinct class identities.
30. Test transformer callbacks under multi-threaded class loading using bounded counters without logging every class.

## 16. Official references still applicable

- [Oracle Java SE 26 — Instrumentation](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): **`isModifiableClass`** and capability independence; retransform/redefine/`addTransformer`; `getAllLoadedClasses`, `isModifiableModule`.
- [Oracle Java SE 26 — java.lang.instrument package](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/package-summary.html): `Premain-Class`, agent startup/dynamic loading, `Can-Retransform-Classes` and `Can-Redefine-Classes` manifest attributes.
- [Oracle Java SE 26 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): callback methods, ordering, null-return semantics, Java module overload.
- [Oracle Java SE 26 — ClassDefinition](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): class + replacement byte array.
- [Oracle Java SE 26 — UnmodifiableClassException](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/UnmodifiableClassException.html): unmodifiable target class.
- [Oracle Java SE 26 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass` in Java 15+.
- [Oracle Java SE 26 — Class.isHidden](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html#isHidden()): hidden class marker.
- [Oracle Java SE 26 — Module](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html): Java platform module behavior.
- [Oracle Java SE 26 — ClassLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html): class identity/loader behavior.
- [Oracle Java SE 26 — ProtectionDomain](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/ProtectionDomain.html): code source/security context.
- [Oracle Java SE 26 — Jar Tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html): creating agent JARs/manifests.
- [Oracle Java SE 26 — Java Launcher](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `-javaagent` JVM startup option.
- [Oracle Java SE 26 — java.base Module](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/module-summary.html): module system, runtime classes.
- [Oracle Java SE 17 — Instrumentation](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): Java 17 source/target API availability.
- [Oracle Java SE 17 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): Java 17 transformer API.
- [Oracle Java SE 17 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): hidden-class API in JDK 17.
- [OpenJDK — JEP 451: Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451): integrity-by-default and dynamic agent-loading policy.
- [JVM Tool Interface — RedefineClasses / RetransformClasses](https://docs.oracle.com/javase/8/docs/platform/jvmti/jvmti.html): historical API names/contracts still referenced; consult the **current JDK/JVMTI runtime specification** for detailed restrictions during implementation rather than following legacy workarounds.

**Remember:** `isModifiableClass(Class<?>)` is a **per-class eligibility check**, not permission to perform arbitrary modifications. To call `retransformClasses`, you **simultaneously** need `isRetransformClassesSupported() == true` and an eligible class; to call `redefineClasses`, you need `isRedefineClassesSupported() == true` and an eligible class. Primitive/array classes are never modifiable, and hidden classes cannot be retransformed/redefined on modern JVMs. The manifest and JVM support determine operation capabilities; bytecode/structural constraints determine whether the actual operation succeeds. The two agent JARs verified a crucial case: **`class modifiable=true` even when both capabilities are `false`**. Never skip this check when writing modern Java instrumentation agents.
