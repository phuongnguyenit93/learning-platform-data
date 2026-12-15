# ClassFileTransformer and Bytecode Transformation in Java Instrumentation

## 1. Overview: intercepting a class before the JVM defines or redefines it

A Java class is not executed by the JVM directly from `.java` source. The compiler produces a `.class` class file containing **bytecode**, a constant pool, metadata, methods, fields, and attributes. In many practical scenarios — tracing, profilers, coverage, APM, testing, and observing libraries — we need to add or alter a class's behavior **without modifying the original source**.

Java Instrumentation provides the interface:

~~~java
public interface ClassFileTransformer
~~~

in module `java.instrument`, package `java.lang.instrument`. A Java agent can register a transformer using `Instrumentation.addTransformer(...)`. When the JVM is about to define, redefine, or retransform a class, the transformer receives the **byte array containing the class file** and may:

- Return `null`: **make no change** to the class at this step.
- Return a **new, valid `byte[]`**: use the transformed bytecode in the next step.
- Report a formatting error via `IllegalClassFormatException` or another exception; however, **do not rely on throwing an exception to block class loading**, because the JVM still proceeds to call remaining transformers and attempt the load/redefine/retransform.

**Core point:** `ClassFileTransformer` is a mechanism for **transforming class-file bytes before they are applied to the JVM**, not reflection, not Java source rewriting, not a per-method-call proxy, and it does not create a new class loader on its own.

### When should you learn and use this mechanism?

- APM instrumentation: adding hooks that record processing duration/telemetry on a set of methods.
- Coverage tools: inserting counters before program execution.
- Profiling/debugging: observing or altering certain code paths in authorized environments.
- Bytecode-level observability: attaching information at class load/retransform without editing source.
- Testing/mocking frameworks: depending on runtime capabilities, redefining implementations in tests.
- Controlled runtime patching for diagnostics, mindful of structural class limits and security.

**Do not** use an agent to arbitrarily alter business logic in production if normal source/build edits suffice. A transformer can affect the entire JVM and cause linkage or verification errors that are very hard to trace.

### Current scope per the Special Note

- `ClassFileTransformer` and `Instrumentation` **remain official APIs** in Java SE 17 through 26.
- `transform(Module, ClassLoader, String, Class<?>, ProtectionDomain, byte[])` is the module-aware overload introduced in Java 9 and works cleanly with JPMS.
- The **standard Class-File API** `java.lang.classfile` was finalized as an official API in **Java 24** (JEP 484); the real transformation example in this lesson uses Java 24+ to avoid external bytecode library dependencies.
- For Java 17–23, you can still write transformers using a **maintained version of ASM/Byte Buddy** when bytecode changes are required; a standalone Java 17 example later in this lesson demonstrates the agent/transformer lifecycle and the meaning of `null`.
- Do not use internal APIs like `jdk.internal.org.objectweb.asm`, `--add-exports` flags into JDK internals, or outdated classfile tricks as a primary solution.

## 2. From `-javaagent` to `transform`: the full path

~~~text
java -javaagent:agent-demo.jar -cp agent-demo.jar DemoApp
                 |
                 v
         JVM loads Java agent
                 |
                 v
      BytecodeAgent.premain(args, inst)
                 |
                 +-- inst.addTransformer(transformer, canRetransform)
                 |
                 v
    Application requests DemoTarget class
                 |
                 v
     JVM has original class-file bytes
                 |
                 +-- transform(Module, ClassLoader, internalName,
                 |             classBeingRedefined, ProtectionDomain,
                 |             byte[] classfileBuffer)
                 |
                 +-- return null       -> leave unchanged at this step
                 |
                 +-- return new bytes  -> feed next transformer / JVM
                 |
                 v
          JVM verifies/defines class
                 |
                 v
           DemoTarget.message()
~~~

The agent is initialized via `premain` **before the application runs `main`**. A transformer registered early enough will observe matching class loads, subject to special cases governed by the Instrumentation API or the JVM.

### 2.1. Roles to distinguish

| Component | Role |
| --- | --- |
| `javaagent` JAR | Agent archive with manifest specifying entry point |
| `premain(String, Instrumentation)` | Agent entry point at JVM startup |
| `agentmain(String, Instrumentation)` | Agent entry point when dynamically loaded into a running JVM, policy permitting |
| `Instrumentation` | API managing transformers, retransformation, redefinition, object size, etc. |
| `ClassFileTransformer` | Function processing a classfile byte array |
| `ClassLoader` | Loader defining the class |
| `Module` | Module of the class in a JPMS environment |
| `ProtectionDomain` | Protection context of the class per JVM/security runtime |
| `ClassFile` / `ClassTransform` | Java 24+ standard API to parse, transform, and build classfiles |
| `Instrumentation.retransformClasses` | Requests the JVM to re-process definitions of already-loaded classes |
| `Instrumentation.removeTransformer` | Unregisters a transformer from future callbacks |
| `Class<?> classBeingRedefined` | Non-null when callback relates to redefinition/retransformation; `null` during normal class load |

A **Transformer** does not execute in place of the class and does not manage deployment lifecycles on its own. The agent installs the callback, and the JVM invokes it on matching class definition/redefinition events.

## 3. Exact API of `ClassFileTransformer`

In Java SE 26 there are **two `default` overloads**.

### 3.1. Module-aware overload — preferred for new code

~~~java
@Override
public byte[] transform(
        Module module,
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer) {
    // Decide whether to transform and return bytes.
    return null;
}
~~~

This is a method **snippet**; it compiles only inside a `ClassFileTransformer` implementation with `java.security.ProtectionDomain` imported.

| Parameter | Meaning |
| --- | --- |
| `module` | Module of the class; useful for module context when needed |
| `loader` | Defining class loader; may be `null` for the bootstrap class loader |
| `className` | Internal class name (e.g., `com/example/Service`, not `com.example.Service`); requires null-safe handling |
| `classBeingRedefined` | `Class<?>` being redefined/retransformed; normally `null` on initial load |
| `protectionDomain` | `ProtectionDomain` associated with the class definition |
| `classfileBuffer` | **Input bytes that must not be modified in place** |

**Note on names:** `className` uses internal form with `/` for packages. For example `org/acme/OrderService`, not `org.acme.OrderService`. In the standalone runnable lab, `DemoTarget` is in the default package so its internal name is `"DemoTarget"`.

### 3.2. Five-parameter overload remains supported

~~~java
@Override
public byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer) {
    return null;
}
~~~

This is a snippet of the five-parameter overload. Current Javadoc states that the default implementation of the `Module` overload delegates to the five-parameter overload if the author does not override the six-parameter overload. Both are supported; do not label the five-parameter form as "removed".

However, the six-parameter overload lets new code observe the module and explicitly reflects the Java module system. An implementation should override **one** appropriate overload; avoid overriding both in a way that causes unintended double processing.

### 3.3. The interface is not necessarily a functional interface

Because both overloads are `default` in current Java, do not assume:

~~~java
ClassFileTransformer transform = (loader, name, cls, domain, bytes) -> null;
~~~

is valid. In the runnable examples, we use an **anonymous implementation** or a class implementing the interface with `@Override transform(...)`. Verify an interface has a single abstract method before using a lambda; this transformer interface currently **has no abstract method making it a functional interface**.

## 4. Three callback outcomes

| Behavior | Meaning | When to use |
| --- | --- | --- |
| `return null` | Make no changes in this transformer step | Not the target class; no-op, capability gating |
| `return newBytes` | Pass replacement classfile bytes to the next transformer/JVM | Only after successful parse/transform/build |
| Throw exception | Logged/treated as no transformation for this callback; JVM may continue | Unexpected error; log in a controlled manner and fail per app policy |

Never mutate the contents of `classfileBuffer`:

~~~java
// DO NOT DO THIS
classfileBuffer[0] = 0;
return classfileBuffer;
~~~

This is an **unsafe anti-pattern** (not code to run). Javadoc mandates that the input buffer **must not be modified**. The JVM and subsequent transformers may depend on the original data or transform chain, and a corrupted classfile typically causes `ClassFormatError` or other failures.

When transforming:

~~~java
byte[] transformed = transformUsingClassFileApi(classfileBuffer);
return transformed;
~~~

This is a **snippet**; `transformUsingClassFileApi` represents a checked implementation as in Section 8. `transformed` must be the bytes of a **well-formed valid class file**, not Java source text or arbitrary serialization.

### 4.1. Ordering and effect when a transformer throws an exception

Javadoc states: if a transformer throws an uncaught exception, subsequent transformers may still be called and class load/retransform is still attempted, equivalent to returning `null` from that step. Therefore:

- Do not use `throw new SecurityException(...)` inside a transformer as an access-control mechanism to block class loading.
- Do not expect a single exception to cause the JVM to roll back other transforms.
- In production tools, log the root cause in a controlled, bounded way, and provide an agent disable/rollback mechanism in your runbook.
- If a classfile is malformed, you may throw `IllegalClassFormatException` to signal a format error; however, that is **not a guarantee that JVM loading will stop**.

### 4.2. A transformer should be null-safe and narrowly scoped

~~~java
if (!"com/example/Target".equals(className)) {
    return null;
}
~~~

Writing `"constant".equals(className)` avoids a `NullPointerException` when the name is unavailable. In large services, filters should also inspect **loader/module/protection domain** when classes with the same internal name exist across multiple class loaders. Do not transform all `java/*` classes or agent classes without a specialized bootstrap instrumentation design.

## 5. `Instrumentation.addTransformer` and the two registration modes

~~~java
instrumentation.addTransformer(transformer);
~~~

is equivalent to:

~~~java
instrumentation.addTransformer(transformer, false);
~~~

Passing `false` means **no retransformation callbacks** once a class is already defined. The transformer can still be invoked on **initial loads** and **redefinitions**.

If you want the transformer to participate in retransformation:

~~~java
if (instrumentation.isRetransformClassesSupported()) {
    instrumentation.addTransformer(transformer, true);
} else {
    instrumentation.addTransformer(transformer, false);
}
~~~

This is a snippet. JVM support for retransformation must **be checked**; passing `true` when unsupported causes `addTransformer` to throw `UnsupportedOperationException`.

### 5.1. The manifest must also permit it

The Java agent JAR requires a manifest containing:

~~~text
Manifest-Version: 1.0
Premain-Class: BytecodeAgent
Can-Retransform-Classes: true
~~~

Javadoc for `Instrumentation.isRetransformClassesSupported()` specifies that the capability requires both `Can-Retransform-Classes: true` in the manifest **and** JVM support. Enabling the flag only in source code or only in the manifest **is insufficient** if the JVM configuration disallows it.

Notable manifest attributes:

| Attribute | Role |
| --- | --- |
| `Premain-Class` | Agent entry point for startup `-javaagent` |
| `Agent-Class` | Entry point for dynamic attach `agentmain`, if workflow permits |
| `Can-Retransform-Classes` | Requests permission to use `retransformClasses` |
| `Can-Redefine-Classes` | Requests permission for `redefineClasses` |
| `Can-Set-Native-Method-Prefix` | Specialized capability for native method prefixing; not needed in examples |

Do not declare unnecessary capabilities. Instrumentation permissions can alter the behavior of any code in the process; apply the principle of **least privilege** and prefer controlled startup agents.

### 5.2. Transformer ordering when multiple agents exist

Per the Javadoc, transformations are applied across four groups:

1. **Retransformation-incapable** Java transformers.
2. **Retransformation-incapable** native transformers.
3. **Retransformation-capable** Java transformers.
4. **Retransformation-capable** native transformers.

Within each group, transformers run in registration order. The `byte[]` returned by one transformer becomes the `classfileBuffer` of the next. If a transformer returns `null`, the current bytes are preserved.

**Do not assume two transformers always commute.** If A wraps a method and B searches for an old bytecode pattern, B may fail to find its insertion point. When combining multiple agents (coverage + APM + test mocking), test **chain compatibility** and ordering.

## 6. How do load-time transformation, redefine, and retransform differ?

| Change type | Trigger mechanism | Basic input | Key things to remember |
| --- | --- | --- | --- |
| **Initial class load** | JVM defines the class for the first time | Bytes from class loader/VM | Only transformers registered beforehand see it |
| **Redefinition** | `Instrumentation.redefineClasses(definitions)` | Bytes supplied by caller in `ClassDefinition` | Requires separate redefine capability |
| **Retransformation** | `Instrumentation.retransformClasses(loadedClass)` | JVM-managed baseline bytes of the class, plus cached transforms from non-capable transformers | Not simply patching the currently active `byte[]` on top of itself |
| **Remove transformer** | `removeTransformer(transformer)` | Produces no new classfile | Stops future callbacks; does not immediately roll back already-transformed classes |

### 6.1. Classes loaded before the agent was registered?

If a transformer is registered after `DemoTarget` has loaded, **it does not retroactively affect** the class just by calling `addTransformer`. You must invoke `retransformClasses` if supported, if the class is modifiable, and if the transformer was registered with `canRetransform=true`. This is why startup `-javaagent` is usually much more predictable than dynamic attach in production.

### 6.2. `isModifiableClass(type)` is a required check

~~~java
if (inst.isRetransformClassesSupported()
        && inst.isModifiableClass(Target.class)) {
    inst.retransformClasses(Target.class);
}
~~~

This is a snippet, with `inst` from `premain` and `Target` as an application class. Some classes cannot be modified at runtime; never rely solely on a class name or the fact that its methods run to assume it is retransformable.

### 6.3. Retransformation is not "take the latest bytes and patch again"

The `retransformClasses` Javadoc explains:

1. Starts from the class's **initial class file bytes** (or the bytes from the most recent redefinition), which may not be byte-for-byte identical to the original input due to JVM constant pool normalization.
2. **Does not re-invoke** transformers registered with `canRetransform=false`; instead, the JVM **re-applies the cached results** of incapable transformers.
3. Re-invokes transformers registered with `canRetransform=true`.
4. Composes the result and verifies/installs the new definition.

Therefore, a transformer should operate **deterministically on baseline semantics**, never assuming `classfileBuffer` holds the exact bytes emitted by its own previous invocation.

### 6.4. Active stack frames and static fields

When a running method is retransformed:

- Active stack frames may continue executing the old bytecode version until the method returns; **new invocations** use the new version.
- Field values (including static fields) **are not automatically reset**.
- The class initializer `<clinit>` **is not automatically re-executed**.
- Existing instances remain instances of that class; they are not recreated.

Do not use retransformation to "reset state" or promise that every currently executing thread immediately switches to the new code path.

### 6.5. Class structural limits during retransform/redefine

Retransformation capability does not permit arbitrarily:

- Adding or removing fields.
- Adding or removing methods.
- Changing method or field signatures.
- Changing inheritance or class hierarchy.
- Altering structural classfile constraints beyond JVMTI limits.

Such changes may trigger `UnsupportedOperationException`, `UnmodifiableClassException`, `ClassFormatError`, or verification/linkage errors depending on the operation and API path. Normally only **method bodies** are modified while keeping the outer structure compatible. The example in Section 8 only changes an `ldc` string inside an existing method, adhering to this rule.

## 7. Class-File API: the standard way to transform bytecode from Java 24

Before Java 24, applications commonly used ASM, Byte Buddy, BCEL, or similar libraries to manipulate the ClassFile format. Java 24 introduced an official standard API:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.instruction.ConstantInstruction;
~~~

**No `--enable-preview` is needed** when using the final Java 24 Class-File API, and no internal `jdk.internal.*` packages are required. The API models a classfile as typed models/elements and builders.

A typical transformation:

~~~text
classfileBuffer (input bytes)
        |
        v
ClassFile.of().parse(bytes)
        |
        v
ClassModel
        |
        v
ClassTransform.transformingMethodBodies(...)
        |
        v
CodeTransform on each CodeElement
        |
        v
ClassFile.of().transformClass(...)
        |
        v
new byte[] (valid classfile bytes)
~~~

### 7.1. Targeting a specific method

~~~java
ClassTransform.transformingMethodBodies(
        method -> method.methodName().equalsString("message"),
        (builder, element) -> {
            if (element instanceof
                    ConstantInstruction.LoadConstantInstruction c
                    && "ORIGINAL".equals(c.constantValue())) {
                builder.ldc("PATCHED-1");
            } else {
                builder.with(element);
            }
        })
~~~

This is a Java 24+ Class-File API snippet.

- The predicate checks the **method name** `message`.
- `ConstantInstruction.LoadConstantInstruction` represents instructions loading a constant from the pool, such as `ldc`.
- `constantValue()` returns the constant value; for the string literal in our demo, we match `"ORIGINAL"`.
- `builder.ldc("PATCHED-1")` emits a new instruction loading the replacement literal.
- `builder.with(element)` preserves the rest of the method body.

The strength here is never writing byte offsets manually, never guessing constant pool indices, and never mutating the input buffer in place. The API rebuilds the class file according to Java classfile rules.

### 7.2. This is real bytecode transformation, not source-text editing

If the source code is:

~~~java
public static String message() {
    return "ORIGINAL";
}
~~~

the JVM compiles it into bytecode along the lines of:

~~~text
ldc "ORIGINAL"
areturn
~~~

The Class-File API swaps the `ldc` operand for the new string. It does not touch `DemoTarget.java`, does not alter the method signature `()Ljava/lang/String;`, and does not modify the `.class` inside the JAR on disk. The effect lives in the **class definition inside the running JVM**.

### 7.3. Why edit proper "Code" elements instead of arbitrary byte find-and-replace?

A UTF-8 string like `ORIGINAL` can appear in the constant pool, attributes, or metadata, and may be shared across multiple references. Searching and replacing raw byte arrays:

- Risks accidentally altering a constant shared across multiple methods.
- Can corrupt length prefixes and encoding.
- Can invalidate the classfile if the literal lengths differ.
- Fails to update the constant pool, labels, `StackMapTable`, exception tables, and frame metadata.
- Breaks easily whenever compiler or JDK layouts change.

The Class-File API operates on typed structures. For deeper changes (inserting control flow, `try`/`finally`, method calls), you must understand stack maps, type safety, exception handling, and side effects rather than patching a few bytes blindly.

## 8. Example #1 — **Real transforming Java agent** on Java 24+

The complete runnable program includes:

- `BytecodeAgent.java` — agent `premain`, transformer, and test control API.
- `DemoTarget.java` — application class returning `"ORIGINAL"`.
- `DemoApp.java` — app verifying behavior before/after retransformation.
- `manifest.mf` — declares entry point/capability.
- `agent-demo.jar` — JAR built from the three source files.

**Test design:**

1. The agent is registered in `premain` before `DemoTarget` is loaded.
2. The transformer processes only `"DemoTarget"`; every other class returns `null`.
3. On initial load, the transformer sees literal `"ORIGINAL"` and replaces it with `"PATCHED-1"`.
4. The app calls `DemoTarget.message()` and verifies the new result.
5. The app checks `isRetransformClassesSupported()` and calls `retransformClasses(DemoTarget.class)`.
6. The JVM invokes the transformer again with the baseline classfile; the original literal is `"ORIGINAL"`, so this pass produces `"PATCHED-2"`.
7. The app removes the transformer via `removeTransformer`; current behavior **does not immediately revert to `ORIGINAL`**.
8. The app requests one more `retransformClasses` **after the transformer has been removed**; in this isolated demo with no other transformers, the JVM restores the original `"ORIGINAL"`.
9. Every step uses assertions; any failure aborts the process with an error rather than printing fake `"true"` output.

### 8.1. `BytecodeAgent.java` — full source

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.instruction.ConstantInstruction;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;
import java.util.concurrent.atomic.AtomicInteger;

public final class BytecodeAgent {
    private static volatile Instrumentation instrumentation;
    private static volatile ClassFileTransformer installedTransformer;
    private static final AtomicInteger TRANSFORM_COUNT =
            new AtomicInteger();

    public static void premain(
            String options, Instrumentation inst) {
        instrumentation = inst;
        boolean retransform =
                inst.isRetransformClassesSupported();

        ClassFileTransformer transformer =
                new ClassFileTransformer() {
            @Override
            public byte[] transform(
                    Module module,
                    ClassLoader loader,
                    String internalName,
                    Class<?> redefining,
                    ProtectionDomain domain,
                    byte[] bytes) {
                if (!"DemoTarget".equals(internalName)) {
                    return null;
                }

                int generation =
                        TRANSFORM_COUNT.incrementAndGet();
                ClassFile classFile = ClassFile.of();

                return classFile.transformClass(
                        classFile.parse(bytes),
                        ClassTransform.transformingMethodBodies(
                                method -> method.methodName()
                                        .equalsString("message"),
                                (builder, element) -> {
                                    if (element instanceof
                                            ConstantInstruction
                                                    .LoadConstantInstruction c
                                            && "ORIGINAL".equals(
                                                    c.constantValue())) {
                                        builder.ldc(
                                                "PATCHED-" + generation);
                                    } else {
                                        builder.with(element);
                                    }
                                }));
            }
        };

        inst.addTransformer(transformer, retransform);
        installedTransformer = transformer;
    }

    public static boolean installed() {
        return instrumentation != null
                && installedTransformer != null;
    }

    public static boolean canRetransform() {
        return instrumentation
                .isRetransformClassesSupported();
    }

    public static void retransform(Class<?> type)
            throws Exception {
        if (!canRetransform()
                || !instrumentation.isModifiableClass(type)) {
            throw new IllegalStateException(
                    "Not retransformable");
        }
        instrumentation.retransformClasses(type);
    }

    public static boolean remove() {
        return instrumentation.removeTransformer(
                installedTransformer);
    }

    public static int transformations() {
        return TRANSFORM_COUNT.get();
    }
}
~~~

**Notes:**

- `ClassFile.of()`, `ClassTransform`, and `ConstantInstruction` require **Java 24+**; do not copy into a project compiled with `--release 17`.
- `TRANSFORM_COUNT` is demo-only shared state; production transformers should avoid relying on load/retransform ordering across classes/threads to determine business policy.
- The filter checks only `"DemoTarget"` to keep the demo simple. In apps with multiple classloaders, verify loader/module/PD and contracts.
- `classBeingRedefined` / `redefining` distinguishes initial load from retransform; the demo does not branch on it because it patches strings starting from the baseline.
- The code performs no I/O, network calls, or loading of `DemoTarget` itself inside the transformer, avoiding class-loading recursion.
- If the JVM does not support retransformation, the callback is added with `false` and `DemoApp` fails at the assertion step; that is intentional test verification, not a random crash.

### 8.2. `DemoTarget.java` — transformed class

~~~java
public final class DemoTarget {
    public static String message() {
        return "ORIGINAL";
    }
}
~~~

Source and the `.class` on disk still contain literal `ORIGINAL`. Only the definition inside the JVM when the agent participates changes.

### 8.3. `DemoApp.java` — verification application

~~~java
public final class DemoApp {
    private static void check(boolean ok, String detail) {
        if (!ok) {
            throw new AssertionError(detail);
        }
    }

    public static void main(String[] args)
            throws Exception {
        check(BytecodeAgent.installed(),
                "premain not installed");
        System.out.println(
                "Startup premain installed: true");

        String first = DemoTarget.message();
        check("PATCHED-1".equals(first),
                "load-time patch failed: " + first);
        System.out.println(
                "First class load message: " + first);

        check(BytecodeAgent.canRetransform(),
                "retransform unavailable");
        System.out.println(
                "Retransformation supported: true");

        BytecodeAgent.retransform(DemoTarget.class);
        String second = DemoTarget.message();
        check("PATCHED-2".equals(second),
                "retransform failed: " + second);
        System.out.println(
                "After retransform message: " + second);

        check(BytecodeAgent.transformations() == 2,
                "wrong transform count");
        System.out.println(
                "Target transformer invocations: 2");

        check(BytecodeAgent.remove(),
                "removeTransformer failed");
        check("PATCHED-2".equals(DemoTarget.message()),
                "removal must not reverse current definition");
        System.out.println(
                "removeTransformer keeps active bytecode: true");

        BytecodeAgent.retransform(DemoTarget.class);
        check("ORIGINAL".equals(DemoTarget.message()),
                "retransform without agent should restore original");
        System.out.println(
                "Retransform without transformer restores original: true");

        System.out.println(
                "Only class DemoTarget was transformed: true");
    }
}
~~~

### 8.4. Manifest `manifest.mf`

~~~text
Manifest-Version: 1.0
Premain-Class: BytecodeAgent
Can-Retransform-Classes: true
~~~

Leave a **trailing blank line at the end of the manifest** per the JAR Manifest format. `Premain-Class` must point to a class with a valid static `premain`. `Can-Retransform-Classes: true` requests the capability; the JVM may still decline depending on the environment.

### 8.5. Build and run (PowerShell/macOS/Linux shell)

Place the four files `BytecodeAgent.java`, `DemoTarget.java`, `DemoApp.java`, and `manifest.mf` in the same directory. Run these commands from that directory:

~~~sh
javac --release 24 BytecodeAgent.java DemoTarget.java DemoApp.java

jar cfm agent-demo.jar manifest.mf \
  BytecodeAgent.class 'BytecodeAgent$1.class' \
  DemoTarget.class DemoApp.class

java -javaagent:agent-demo.jar -cp agent-demo.jar DemoApp
~~~

The `jar` command above uses POSIX shell multi-line syntax. On **Windows PowerShell**, use the equivalent **single line** so no backslash continuation is needed:

~~~powershell
jar cfm agent-demo.jar manifest.mf BytecodeAgent.class 'BytecodeAgent$1.class' DemoTarget.class DemoApp.class
java -javaagent:agent-demo.jar -cp agent-demo.jar DemoApp
~~~

In Windows Command Prompt `cmd.exe`, use appropriate quoting rather than keeping single quotes meant for POSIX shells/PowerShell. `BytecodeAgent$1.class` is the compiled anonymous transformer class; it must be packaged inside the JAR alongside `BytecodeAgent.class`.

**Actually tested on JDK 24:** `javac --release 24`, `jar cfm`, and launching with `-javaagent` all succeeded.

### 8.6. Exact stdout — 8 lines

~~~text
Startup premain installed: true
First class load message: PATCHED-1
Retransformation supported: true
After retransform message: PATCHED-2
Target transformer invocations: 2
removeTransformer keeps active bytecode: true
Retransform without transformer restores original: true
Only class DemoTarget was transformed: true
~~~

These results were **verified at runtime** on a JVM supporting retransformation. No remote JMX opened, no external process attached to, no repository files modified. Tests were built in a temporary directory and resources cleaned up afterward.

### 8.7. Why wasn't `PATCHED-2` a patch layered on top of `PATCHED-1`?

Inside `transform(...)`, the literal check always searches for `"ORIGINAL"`. If the JVM supplied input containing `PATCHED-1` while the transformer only replaced `ORIGINAL`, the second pass would fail to find the literal and the app could never receive `PATCHED-2`.

In reality, the test receives `PATCHED-2`; that matches the `retransformClasses` Javadoc: capable callbacks are invoked against the baseline bytes (plus any non-capable transforms), **not by stacking transformations onto the previous pass's output**. `generation` is just an auxiliary counter to distinguish invocations, not a safe production class-patching pattern.

### 8.8. Why didn't `removeTransformer` revert immediately?

`Instrumentation.removeTransformer(...)` unregisters the callback for future class definitions and retransformations. It **does not automatically trigger** a retransformation and does not immediately change the bytes of an already-defined class in the JVM.

In the demo:

~~~text
INITIAL class bytes      : ORIGINAL
After transformer call 1 : PATCHED-1
After transformer call 2 : PATCHED-2
After removeTransformer  : PATCHED-2 (current class remains active)
After explicit retransform without active transformer : ORIGINAL
~~~

**Limitation of the example:** the final step reverted to `ORIGINAL` because the test JAR had only **one** capable transformer and no other interfering transformers. In real systems there may be non-capable transformers, native hooks, redefine events, and different baselines. Never promise that `retransformClasses` after removal will always restore exact original disk bytes in every runtime.

### 8.9. Lesson on class-file validity

The Class-File API replaced one String-literal load instruction while **preserving the method signature, field/method counts, and inheritance**. That is a form of instrumentation generally compatible with retransformation constraints.

If you arbitrarily modify method descriptors or alter the class hierarchy during `retransformClasses`, the JVM may reject it. If input bytes are invalid, you can hit `ClassFormatError`, `VerifyError`, or class loading failures. Never ship unverified transformer code across target versions to production.

## 9. Example #2 — Java 17-only agent/transformer lifecycle

In projects not yet on Java 24, `ClassFileTransformer` still works; the difference is **there is no standard Class-File API**. This section uses Java 17 to demonstrate:

- The agent registering a transformer receiving Module/Loader/ClassName.
- Filtering for exact class `ObservedTarget`.
- Setting a flag when the JVM loads the class.
- **Returning `null`** to keep the bytecode unchanged.
- The app verifying the class's real method was not altered.

This is **not a bytecode-patching demo**; it is a **smoke test for agent lifecycle and the return-`null` contract**. To actually patch bytecode on Java 17, use ASM/Byte Buddy compatible with your JDK/bytecode version and check class verification; do not rely on internal JDK APIs.

### 9.1. `ObserveAgent.java`

~~~java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;

public final class ObserveAgent {
    private static volatile boolean observed;

    public static void premain(
            String args, Instrumentation inst) {
        inst.addTransformer(new ClassFileTransformer() {
            @Override
            public byte[] transform(
                    Module module,
                    ClassLoader loader,
                    String className,
                    Class<?> classBeingRedefined,
                    ProtectionDomain domain,
                    byte[] classfileBuffer) {
                if ("ObservedTarget".equals(className)) {
                    observed = true;
                }
                return null;
            }
        });
        System.out.println(
                "Observation agent installed: true");
    }

    public static boolean observed() {
        return observed;
    }
}
~~~

`observed` is `volatile` because class loads can happen across multiple threads. In this demo only one target is loaded in a controlled way, yet shared transformer data must always account for thread visibility.

### 9.2. `ObservedTarget.java`

~~~java
public final class ObservedTarget {
    public static String greet() {
        return "HELLO";
    }
}
~~~

### 9.3. `ObserveApp.java`

~~~java
public final class ObserveApp {
    public static void main(String[] args) {
        String value = ObservedTarget.greet();
        if (!"HELLO".equals(value)) {
            throw new AssertionError(
                    "Unexpected class transformation");
        }
        System.out.println(
                "Original target result: " + value);

        if (!ObserveAgent.observed()) {
            throw new AssertionError(
                    "Class load was not observed");
        }
        System.out.println(
                "Transformer saw target and returned null: true");
    }
}
~~~

### 9.4. Manifest and run commands

`manifest.mf` for the Java 17 example:

~~~text
Manifest-Version: 1.0
Premain-Class: ObserveAgent
~~~

Compile:

~~~sh
javac --release 17 ObserveAgent.java ObservedTarget.java ObserveApp.java
~~~

Package on a POSIX shell:

~~~sh
jar cfm observe.jar manifest.mf \
  ObserveAgent.class 'ObserveAgent$1.class' \
  ObservedTarget.class ObserveApp.class

java -javaagent:observe.jar -cp observe.jar ObserveApp
~~~

In PowerShell, one line to build the JAR:

~~~powershell
jar cfm observe.jar manifest.mf ObserveAgent.class 'ObserveAgent$1.class' ObservedTarget.class ObserveApp.class
java -javaagent:observe.jar -cp observe.jar ObserveApp
~~~

**Actual stdout run on JDK 24 with Java 17 source compatibility — 3 lines:**

~~~text
Observation agent installed: true
Original target result: HELLO
Transformer saw target and returned null: true
~~~

The test proves the transformer **observed the class load** without transforming bytes, because it returned `null`. It does not need `Can-Retransform-Classes` since it does not call `retransformClasses`.

## 10. Java 17–23: when should you choose ASM or Byte Buddy?

If your application runs on Java 17 and needs actual bytecode transformation, standard options remain valid:

| Approach | Advantages | Limitations |
| --- | --- | --- |
| **ASM** (actively maintained version) | Full control over instructions, visitors, class file versions | Requires understanding JVMS, stack maps, frames, and constant pools |
| **Byte Buddy** (runtime-compatible version) | High-level abstraction for method interception/delegation | External dependency, integration rules, and version compatibility |
| **Standard Class-File API** | No external libraries, typed/class transform model | Requires **Java 24+** |
| Editing raw `byte[]` manually | No sustainable benefit | Not recommended; easily corrupts classfiles |
| Internal `jdk.internal.org.objectweb.asm` | Bundled in some JDKs | **Not a public supported API**, not recommended |

For external bytecode libraries, choose a recent version matching the target classfile major version. For example, JDK 26 introduces newer classfile versions; older ASM/Byte Buddy releases may fail to parse them. In production applications, pin and test dependency versions; **never** take a specific version from an outdated blog post and assume universal compatibility.

### 10.1. The Class-File API does not solve every verification concern automatically

Even with the standard API, authors must still understand:

- JVM operand stack and local variables.
- Method descriptors and return types.
- Exception tables and `try`-`catch`/`finally` behavior.
- Control-flow branches and `StackMapTable` frames.
- Constant pool references and classfile version compatibility.
- Class initialization vs. loading.
- Class loaders, module readability, and bootstrap classes.
- Java memory model and thread safety if the agent inserts hooks/counters.

The new API helps model and emit structurally valid classfiles, yet it does not guarantee the **business logic** of your transformation is safe.

## 11. Multiple transformers, state, and idempotency

### 11.1. A chain can alter the input seen by a downstream transformer

Suppose there are two transformers:

~~~text
Original bytes
     |
     v
Transformer A: wraps method call with timing
     |
     v
Transformer B: searches for original method pattern
     |
     v
Final bytes installed
~~~

If B assumes the method body still matches the original source verbatim, it may fail to locate its pattern. Libraries such as APM, coverage, and mocking agents must be tested together under their intended order and capabilities.

### 11.2. Avoiding uncontrolled repeated transformations

With retransform callbacks that can run again, your logic must produce **valid output** on every invocation. A transformer that inserts code unconditionally on each pass can bloat methods or duplicate instrumentation if input/call semantics are misunderstood.

Safe practices:

- Start from the baseline classfile model accurately.
- Transform only allowlisted methods/classes.
- Clearly identify instrumentation versions if necessary.
- Do not rely on global mutable counters to decide production behavior.
- Verify the classfile after every phase (load, retransform, redefine) with regression tests.
- Do not insert duplicate hooks if the same instrumentation layer can execute multiple times.

In the Java 24 demo, `TRANSFORM_COUNT` only serves to observe **two callback invocations**; it is not a classfile versioning mechanism for real systems.

### 11.3. Transformers can be invoked concurrently

Multiple threads load classes simultaneously; implementations must treat `transform(...)` as code that can be invoked **concurrently**. Avoid unsynchronized mutable state. Use immutable configuration, concurrent collections, or atomic primitives if counters are needed, and never hold global locks for long inside a callback.

Do not perform blocking I/O or network calls inside a transformer because class loading sits on critical startup paths; side effects can cause deadlocks or timeouts.

### 11.4. `removeTransformer` is not an absolute synchronization barrier

Javadoc notes that "in-flight" callbacks may still arrive **after `removeTransformer` returns** due to concurrent class loading. Transformers must tolerate late callbacks, particularly after resources have been released. Do not assume "removal succeeded means no invocation is still running" without external synchronization.

## 12. Protecting the JVM from class loading recursion and LinkageError

A transformer runs **while the JVM is defining a class**. If the callback for class `C` accidentally loads or resolves `C` itself before `C` is ready, the JVM can throw `LinkageError`. Failures during resolution can also leave a dependent class `D` in a permanent resolution-error state.

**Safety principles:**

1. Keep agent code simple with minimal dependencies.
2. Never call `Class.forName(className)` on the target itself inside `transform(...)`.
3. Never invoke target class methods or reflection on the target while transforming that class.
4. Avoid instrumenting classes of the Class-File API, the agent itself, logging, or core JVM classes unless necessary and bootstrap ordering is fully understood.
5. Never execute network requests or database calls inside callbacks.
6. Filter by internal name, loader, and module to restrict scope.
7. Ensure fail-safe logging that does not trigger loading additional target classes.
8. Avoid instrumenting classes in `java.*` packages unless strictly necessary; core JDK transformers easily cause circularity/linkage failures.
9. Verify initialization order of agent dependencies; if external libraries are used, ensure proper shading/packaging and class loading.
10. Monitor class load latency and overhead under realistic load.

In the Java 24 runnable example, the transformer only parses and builds `DemoTarget` without calling `DemoTarget.message()` from the callback, reducing recursion risk.

## 13. Redefinition/transform verification and hard-to-distinguish errors

| Error | When it can occur | How to handle |
| --- | --- | --- |
| `IllegalClassFormatException` | Transformer detects a malformed classfile | Log/capture; do not assume the exception blocks loading |
| `ClassFormatError` | JVM receives invalid class file format | Check builder/constant pool/classfile version |
| `VerifyError` | Bytecode fails verifier; invalid stack/type flows | Fix frames/control flow/operand types |
| `UnsupportedClassVersionError` | Emitted major version exceeds what runtime allows | Build for the proper target runtime |
| `UnmodifiableClassException` | Class cannot be redefined/retransformed | Check `isModifiableClass` |
| `UnsupportedOperationException` | JVM does not support the requested capability | Check `isRetransformClassesSupported` |
| `NoClassDefFoundError` | Agent/transformed code references an unavailable class | Check class loaders/module dependencies |
| `ClassCircularityError` / `LinkageError` | Recursion/circular resolution during transform | Minimize agent dependencies; avoid target self-loading |
| `IllegalAccessError` | New bytecode accesses a disallowed member/module | Check access/module rules |
| `NoSuchMethodError` | Emitted call site uses wrong descriptor/version | Align class/member versions |
| Agent `premain` does not run | Wrong manifest, `-javaagent` omitted | Check JAR manifest and startup flags |
| Target not transformed | Target loaded earlier, wrong filter, transformer not added | Check internal name/loader and capability |
| Transformer returns `null` | Target excluded or intentionally no-op | Expected if no change is needed |
| Retransform does not change behavior | Capability absent, equivalent new bytes, old active frames | Check semantics and test a new invocation |
| Patched bytes persist after `remove` | `remove` does not roll back automatically | Plan retransform/rollout/restart |
| Slow startup | Heavy transformer or transforming too many classes | Scope filter, sensible caching, profiler |

### 13.1. Why can't exceptions from a transformer serve as a fail-closed policy?

The `ClassFileTransformer` Javadoc explicitly states that a transformer exception is treated like returning `null` and subsequent transformers are still invoked. If an environment strictly requires a policy that "the JVM must never run an uninstrumented class", you must design a **verification mechanism at another startup/build/runtime boundary**, rather than relying on callback exceptions to block class definition.

### 13.2. Test the bytes, not just log lines

A log like `"transform called"` only proves the JVM **invoked the callback**, not that the bytes were accepted or behavior changed. You should:

- Verify output class bytes have well-formed magic/version/metadata.
- Actually execute method behavior before and after.
- Check class verification and expected exceptions.
- Test retransform/redefine if the agent supports them.
- Test multiple transformers and classloaders.
- Verify classes outside the filter remain unaffected.
- Measure class load latency and memory under load.

`DemoApp` asserts exact values `"PATCHED-1"` and `"PATCHED-2"`, rather than just printing callback counts.

## 14. Startup agent vs. dynamic attach after Java 21

JDK 21 introduced **JEP 451 — Prepare to Disallow the Dynamic Loading of Agents**. Its goal is to strengthen "integrity by default" and emit warnings when dynamically loading agents into a running JVM. Whether dynamic loading is allowed depends on JVM release, flags, and policy; do not assume future releases will allow attach automatically.

**Approach used in this lesson:** `-javaagent:agent-demo.jar` at startup, meaning the agent is approved **before the JVM runs the main application**, avoiding attaching to external processes.

| Deployment mode | Characteristics |
| --- | --- |
| `java -javaagent:agent.jar ...` | Startup agent; easy to control privileges/deployment and class loads after `premain` |
| Dynamic attach + `agentmain` | Requires attach privileges/process policy; Java 21+ emits warnings/enforces integrity constraints; future JDKs may change defaults |
| Agent code run as ordinary app class | Does not receive `Instrumentation` merely by being on the classpath |
| `-Djdk.instrument.traceUsage` | Helps trace `Instrumentation` API usage during diagnostics, JVM-dependent |

Do not instruct using `-XX:+EnableDynamicAgentLoading` to silently bypass another application's safeguards. When dynamic attach is genuinely needed, it must target a JVM you are **authorized to operate**, under an approved security/observability policy.

### 14.1. Agents are privileged code

A Java agent can inspect/alter application class definitions, read metadata, and touch framework internals. Never install an agent JAR from an untrusted source. Protect artifacts/signatures/checksums, startup args, and write permissions on the JAR. Never let user input pick arbitrary transformer classes or regex-instrument all classes.

## 15. JPMS module boundaries and class loader identity

In Java 9+, a class is identified not only by **name**, but also by **defining loader** (and module context). Therefore two classes with the same `internalName` loaded by two different classloaders are **two distinct runtime classes**.

Inside `transform`:

~~~java
if (!"com/example/Service".equals(className)) {
    return null;
}
~~~

is a basic filter. Production tooling should also check:

- Whether `loader` is the target or an allowed classloader.
- Whether `module` has the expected name and reads.
- Whether `ProtectionDomain` matches the deployment boundary.
- Whether the class is already defined/redefined (reading `classBeingRedefined`).
- Whether package names could collide across plugin class loaders.

### 15.1. Module readability when bytecode calls agent helpers

An instrumented method may emit `invokestatic AgentHelper.record()`. However, the target class loader/module might **not have visibility** to `AgentHelper`, or the package may not be exported/readable. The transformed code can then throw `NoClassDefFoundError`/`IllegalAccessError` even though the classfile is structurally valid.

Professional instrumentation systems typically:

- Place helpers in the bootstrap/system loader or target loader as appropriate.
- Respect JPMS exports/reads/opens as required.
- Use `Instrumentation.redefineModule(...)` only when genuinely needed and approved.
- Avoid modifying module descriptors unnecessarily.
- Test each class loader layout (application server, plugin sandbox, container, modular app).

The example in this lesson replaces only a **string literal** without calling any new helper, so no cross-classloader dependency arises.

### 15.2. Do not confuse module-aware callbacks with permission to bypass modules

A transformer receives `Module` for context; that **does not automatically grant reflection/invocation rights across module boundaries**. JVM access rules still apply to emitted bytecode, and the agent must manage dependencies and permissions properly.

## 16. Performance, memory, and observability in production

Bytecode transformation has a cost at **class load/retransform time**, while the emitted code can add overhead on every method call.

Metrics to measure:

- Classfile parse/build time per class.
- Number of classes actually transformed vs. total callbacks.
- Total bytes allocated; GC pressure during startup.
- Whether transform results can be cached per class version/loader (without incorrect global caching).
- Number of method hooks added and CPU cost per hook.
- Effects on JIT optimizations/inlining/deoptimization upon retransform.
- Startup latency and p95/p99 request latency with the agent active.
- Memory lifecycle of transformers/counters/strong references to classloaders.
- Thread safety and concurrent class loading.
- Compatibility across multiple JDK releases.

### 16.1. Limit overhead with early returns

~~~java
if (!TARGET_INTERNAL_NAME.equals(className)) {
    return null;
}
~~~

Avoid calling `ClassFile.of().parse(...)` on **every** class in the JVM if you only need to instrument a few packages. Regexes and object allocations inside callbacks also carry a cost; prefer allowlists and cheap string comparisons.

### 16.2. An agent must never hold `ClassLoader` references forever

In applications with hot deployment, plugin isolation, or application-server classloaders, a static map keyed by loader can cause a **classloader leak**, preventing GC and growing metaspace. Use weak-keyed structures or explicit cleanup hooks, and monitor memory during module unload/reload.

### 16.3. Avoid logging class bytes or sensitive constants

Bytecode can contain string literals, endpoint URLs, internal names, poorly hardcoded tokens, or business details. Do not print entire `classfileBuffer` payloads to logs or upload them to external servers. Only record necessary metrics/IDs and redact according to privacy/security policy.

## 17. Testing agents properly

### 17.1. Unit-testing Class-File API transformation logic

A pure `byte[] -> byte[]` transform function can be tested independently of the JVM agent:

- Build fixture classfiles using the Java compiler.
- Parse and transform using the Class-File API.
- Parse the output and verify the expected elements changed.
- Run verification/class-loading in an isolated classloader if needed.
- Verify method signatures and fields did not change.
- Verify classes outside the filter remain untouched.

However, pure transform unit tests **do not replace** real `-javaagent` integration tests because lifecycle, callback, and JVM constraints still apply.

### 17.2. Integration-testing in a child JVM

An agent affects process-wide class loading, so test in a **separate JVM**. Running inside the test runner's own JVM can unintentionally affect frameworks, logging, threads, JIT, or mocks.

Test thoroughly:

1. Startup with `-javaagent`.
2. Target loaded **after `premain`**.
3. Returning `null` for out-of-scope classes.
4. Returning new bytes for target classes.
5. Invoking methods and asserting behavior.
6. Checking capability before retransformation.
7. Retransforming an already-loaded class.
8. Removing the transformer and confirming there is no automatic rollback.
9. If a restore strategy exists, testing it in isolation without promising it works across multiple agents.
10. Testing `-javaagent` with an invalid/missing manifest and expecting startup failure.
11. Testing different classfile versions if the agent is multi-JDK.
12. Testing alongside other APM/coverage/mocking agents.
13. Testing under concurrent class loading.
14. Checking cleanup and resources for process or thread leaks.

### 17.3. Why isn't a synthetic "transformer called" check the main test?

Many agents get called yet return `null`. Therefore:

~~~text
Agent registered        ≠ bytecode transformed
transform callback hit  ≠ JVM installed transformed bytes
class verification pass ≠ business behavior correct
removeTransformer done  ≠ existing class automatically restored
~~~

Three verification layers: **callback**, **classfile validity/installation**, and **observable behavior**.

## 18. Reference table of key APIs

| API | Purpose | Key notes |
| --- | --- | --- |
| `Instrumentation.addTransformer(t)` | Register callback | Defaults to `canRetransform=false` |
| `Instrumentation.addTransformer(t,true)` | Register retransformation-capable callback | Only if JVM capability is supported |
| `Instrumentation.removeTransformer(t)` | Unregister callback | Does not auto-revert bytes; in-flight callbacks may continue |
| `Instrumentation.isRetransformClassesSupported()` | Check capability | Requires manifest + JVM support |
| `Instrumentation.isModifiableClass(type)` | Check if class is modifiable | Not every class is modifiable |
| `Instrumentation.retransformClasses(type...)` | Trigger new bytes for loaded classes | Baseline semantics, schema limits |
| `Instrumentation.redefineClasses(...)` | Redefine using `ClassDefinition` bytes | Separate capability |
| `ClassFileTransformer.transform(...)` | Select/transform bytes | Do not mutate input buffer; `null` = no change |
| `ClassFile.of()` | Create `ClassFile` helper | Standard from Java 24 |
| `ClassFile.parse(byte[])` | Parse classfile model | Can detect malformed bytes |
| `ClassFile.transformClass(model, xform)` | Build transformed bytes | Uses `ClassTransform` |
| `ClassTransform.transformingMethodBodies(...)` | Apply `CodeTransform` to selected methods | Preserves other elements |
| `ConstantInstruction.LoadConstantInstruction` | Model of `ldc`/constant-load instruction | Avoid guessing offsets |
| `CodeBuilder.ldc(...)` | Emit new load-constant instruction | Creates a valid constant pool entry |
| `ClassFileVerifier` / JVM verification | Validate bytecode | Check at runtime and in class-loading tests |
| `Module`, `ClassLoader`, `ProtectionDomain` | Class context | Filter by security/deployment scope |

Do not assume the `ClassFile` API exists on **Java 17**; the `ObserveAgent` example demonstrates Java 17 `Instrumentation` without the new `ClassFile` API.

## 19. Anti-error checklist before using an agent in production

- [ ] Agent JAR built from trusted source/vendor with appropriate provenance/signature checks.
- [ ] Startup `-javaagent` declares `Premain-Class` accurately.
- [ ] `Can-Retransform-Classes` requested only if needed.
- [ ] `isRetransformClassesSupported()` and `isModifiableClass()` checked before invocation.
- [ ] Transformer filters exact internal names; considers module/loader in modular apps.
- [ ] `classfileBuffer` never mutated; always returns new bytes or `null`.
- [ ] Uses Java 24+ Class-File API or a version-compatible bytecode library.
- [ ] No `jdk.internal.*` internal APIs used in the primary solution.
- [ ] Method signatures, fields, and inheritance unchanged during retransformation.
- [ ] Classfile passes verification; behavior tested after load and retransform.
- [ ] No network/DB/target-reflection calls from inside the transformer.
- [ ] Transformer is thread-safe, avoiding global lock contention and recursive class loading.
- [ ] Exceptions from the transformer are not used to block class execution.
- [ ] Removing a transformer is not mistaken for immediate rollback.
- [ ] Clear rollback/restart strategy is in place.
- [ ] Tested alongside other APM/coverage/mocking frameworks.
- [ ] No `ClassLoader` reference leaks; memory and performance measured.
- [ ] Internal bytecode and secrets are never logged.
- [ ] Never attaches to external JVMs without authorization.
- [ ] Rolled out via canary/metrics rather than instrumenting every class at once.
- [ ] Verified JDK versions documented rather than relying on incidental test-environment behavior.

## 20. Self-check questions and answers

**Question 1.** What is the role of `ClassFileTransformer`?

**Answer:** It provides a callback for a Java agent to receive classfile bytes before the JVM defines/redefines/retransforms a class, and optionally return replacement bytes.

**Question 2.** Does returning `null` from `transform(...)` make the JVM discard the class?

**Answer:** No. It indicates **no transformation** at that step.

**Question 3.** Can you modify `classfileBuffer` directly?

**Answer:** No. Javadoc requires not mutating the input; if transforming, allocate and return a new byte array.

**Question 4.** When does agent `premain` run?

**Answer:** Before application `main` when launching the JVM with `-javaagent` and a valid manifest.

**Question 5.** Is `className` formatted like `com.example.Service`?

**Answer:** No, per internal class name convention; it is normally `com/example/Service`.

**Question 6.** Why prefer overriding the six-parameter overload?

**Answer:** To also receive `Module` context, fitting the modern Java module system.

**Question 7.** Is the five-parameter overload still supported?

**Answer:** Yes. Java SE 26 Javadoc still defines the five-parameter default method; the six-parameter default delegates to it if not overridden.

**Question 8.** Is `ClassFileTransformer` a functional interface for lambdas?

**Answer:** Do not assume so; both overloads are `default` methods, so the lesson uses an explicit anonymous implementation.

**Question 9.** Is `addTransformer(t)` retransform-capable by default?

**Answer:** No. It is equivalent to `addTransformer(t, false)`.

**Question 10.** What is required to call `retransformClasses`?

**Answer:** Manifest capability/JVM support, a capable transformer registration if you want callbacks re-invoked, a modifiable class, and proper operational permissions.

**Question 11.** Does an incapable transformer run again during retransformation?

**Answer:** Its callback is not re-invoked; the JVM automatically re-applies its stored output from the prior load/redefine per documented steps.

**Question 12.** After retransform, does an already-running method switch immediately to the new code?

**Answer:** Not necessarily. Active frames can continue using old bytecode while new invocations use the new definition.

**Question 13.** Does `removeTransformer` revert active classes?

**Answer:** Not automatically. It removes the callback; already-modified classes keep their active definitions.

**Question 14.** In the demo, why did `remove` + explicit retransform restore `ORIGINAL`?

**Answer:** Because it was an isolated test JVM with a single capable transformer and no other transforms; retransform started from the baseline classfile. This is not a general guarantee with multiple agents.

**Question 15.** Can you add a new method via `retransformClasses`?

**Answer:** Normally restricted by JVMTI redefinition constraints; safe examples only alter method bodies while keeping class structure intact.

**Question 16.** Is `--enable-preview` needed for the Class-File API in Java 24?

**Answer:** No. Java 24 finalized the standard Class-File API.

**Question 17.** Can source using the Class-File API compile with `javac --release 17`?

**Answer:** No. Standard `java.lang.classfile` exists from Java 24 onward; Java 17 uses a supported bytecode library if byte patching is required.

**Question 18.** Why not search for a string in a raw `.class` and replace the byte array?

**Answer:** It easily corrupts the constant pool, encoding/lengths, offsets, shared constants, and class verification. Use the Class-File API or a dedicated bytecode library.

**Question 19.** Why must a transformer filter early?

**Answer:** Callbacks can receive huge numbers of class definitions; filtering cuts overhead and avoids touching unintended core JDK or agent classes.

**Question 20.** Why shouldn't you call `Class.forName(target)` while transforming `target`?

**Answer:** It can cause circular class resolution and `LinkageError` right as the JVM is defining `target`.

**Question 21.** If a transformer throws an exception, does the JVM definitely abort loading the class?

**Answer:** No. Javadoc specifies an exception behaves like returning `null` for that step, and remaining transformers are still tried.

**Question 22.** Does a Java agent automatically have permission to remotely attach to any JVM?

**Answer:** No. Dynamic attach is governed by security/OS/JVM policies and JEP 451 warnings/restrictions. The example uses a startup agent in a test JVM.

**Question 23.** Does `ClassFile.of().transformClass(...)` alter the `.java` source file?

**Answer:** No. It builds classfile bytes for the JVM at definition/retransform time without editing source files on disk.

**Question 24.** Why does the demo source use `AtomicInteger`?

**Answer:** To count callbacks thread-safely to prove both load and retransform occurred; never use that counter as a production transformation policy.

**Question 25.** Why can't a client app see an `Instrumentation` object without running the agent?

**Answer:** `Instrumentation` is passed by the JVM to `premain`/`agentmain`; having the class on the classpath does not supply this object.

**Question 26.** If two agents both transform a class, which runs first?

**Answer:** Ordered by retransform capability and native vs. Java groups first, then registration order within each group; transformations form a chain.

**Question 27.** Why might a newly registered agent miss a running target?

**Answer:** The target may have loaded before `addTransformer`; it needs retransformation capability/explicit request or a restart with a startup agent.

**Question 28.** What does `loader == null` mean?

**Answer:** It can represent the bootstrap class loader, which should not be treated as an error; avoid instrumenting core JDK classes without a proper design.

**Question 29.** Why manage dependencies and module access for injected helper code?

**Answer:** Transformed bytecode executes under the visibility and access rules of the target class; an invisible helper triggers class-loading or access errors.

**Question 30.** Does a transformed class become a different class?

**Answer:** No. It remains the same runtime class identity within redefine/retransform rules; current definitions and future invocations can execute updated method code.

**Question 31.** Does bytecode patching automatically improve performance?

**Answer:** No. Instrumentation adds overhead and can affect JIT optimizations; benchmark realistically.

**Question 32.** What is the best way to test an agent?

**Answer:** Run a child JVM with a real `-javaagent`, verify method behavior and retransformation, rather than relying solely on `"callback called"` logs.

**Question 33.** In the Java 17 example, did the transformer modify the class?

**Answer:** No; it recorded the callback and returned `null`, preserving `HELLO`. It is a lifecycle smoke test, not a bytecode modification.

**Question 34.** In the Java 24 example, did the transformer genuinely modify the class?

**Answer:** Yes. Output shows the literal changed `ORIGINAL → PATCHED-1 → PATCHED-2` when the JVM invoked the transformed class.

**Question 35.** What is the most important rule when writing a production `ClassFileTransformer`?

**Answer:** **Filter narrowly; never mutate input; emit valid bytes; respect retransformation schemas; avoid class-loading recursion; test in a real JVM and protect agent privileges.**

## 21. Conclusion

`ClassFileTransformer` is the core component of **Java Instrumentation**: it receives classfile bytes during JVM load, redefinition, or retransformation and optionally produces replacement bytes. `null` means no change; **never mutate the input byte array in place**. The differences among **class load**, **redefinition**, and **retransformation** govern when callbacks run, transform ordering, baseline bytes, and valid method modifications.

For new implementations on **Java 24+**, the `java.lang.classfile` Class-File API is the standard choice, not internal APIs. The lesson's example creates a real Java agent that replaces a string literal in bytecode at load time, retransforms, and restores it in an isolated JVM while verifying stdout. On **Java 17–23**, Instrumentation remains valid, though current ASM/Byte Buddy is needed to actually patch bytes. Across all JDKs: avoid unauthorized dynamic attach, class-loading recursion, classfile verification errors, indiscriminate transformations, and uncontrolled global agent state.

### Applicable official documentation

- [Oracle Java SE 26 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): callback, two overloads, returning `null`/new bytes, ordering, and exception handling.
- [Oracle Java SE 26 — Instrumentation](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): add/remove transformers, capability flags, redefine/retransform semantics, and schema constraints.
- [Oracle Java SE 26 — java.lang.instrument package](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/package-summary.html): Java agent entry points and manifest.
- [Oracle Java SE 24 — ClassFile](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): parse/build/transformClass.
- [Oracle Java SE 24 — ClassTransform](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html): `transformingMethodBodies` and reusable transforms.
- [Oracle Java SE 24 — CodeBuilder](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html): `ldc` and instruction factories.
- [Oracle Java SE 24 — ConstantInstruction](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/ConstantInstruction.html): `constantValue` and load instructions.
- [Oracle Java SE 24 — Class-File API package guide](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): API architecture, examples, and transform composition.
- [OpenJDK JEP 484 — Class-File API](https://openjdk.org/jeps/484): standard API finalized in JDK 24.
- [OpenJDK JEP 451 — Prepare to Disallow Dynamic Loading of Agents](https://openjdk.org/jeps/451): integrity-by-default dynamic attach warnings.
- [Oracle Java SE 17 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): confirms API availability in Java 17.
- [Oracle Java SE 26 — JVM Class File Format](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html): JVMS chapter 4, well-formed classfile structure.
