# Retransformation-Capable Transformers and Callback Rules in Java Instrumentation

## 1. The problem and key outcomes

A Java agent can intercept **class file bytes before the JVM installs the class definition**. This is the foundation of instrumentation: tracing, code coverage, performance profiling, observability, and approved bytecode-manipulation tools.

However, once a class **is already loaded**, calling `Instrumentation.retransformClasses(...)` does not mean "the JVM re-runs every transformer identically to load time" or "takes the just-transformed bytecode and piles another transformation on top".

**Current Java SE 26 rules:**
- A transformer registered with `canRetransform=false` runs when a class is **loaded/redefined** and **is not invoked again** during retransformation. Its previously transformed output is **automatically reused** by the JVM.
- A transformer registered with `canRetransform=true` runs when a class is **loaded/redefined** and is **invoked again** during retransformation.
- The JVM orders transformers by **capability group** first, and then by registration order within each group.
- During retransformation, the JVM starts from the initial class definition data or the most recent redefinition (which may differ byte-for-byte due to JVM constant-pool normalization), **not cumulatively from the prior retransform-capable pass's output**.
- Retransform capability is an **optional JVM capability**, usable only when the agent manifest declares `Can-Retransform-Classes: true` and the JVM permits it.

This lesson, **"Retransformation-Capable Transformers and Callback Rules"** under the **Instrumentation** topic, walks from contracts and callback parameters to a real runnable Java agent.

After studying this lesson, you will be able to:
1. Distinguish `premain`/`agentmain` and how classes receive `Instrumentation`.
2. Understand `addTransformer(transformer)`, `addTransformer(transformer, false/true)`, `isRetransformClassesSupported()`, and `isModifiableClass()`.
3. Distinguish **load**, **redefinition**, and **retransformation**.
4. Predict which callbacks run and their actual order, even when registration order is reversed.
5. Know that retransformation-incapable transformers **do not run again**, yet their previous effect can persist.
6. Avoid confusing a retransform-capable transformer's input with bytecode **already emitted by its previous capable pass**.
7. Understand the contracts of both the six-argument `transform(Module, ...)` and five-argument `transform(...)`.
8. Handle `null`, `IllegalClassFormatException`, transformer exceptions, class schema restrictions, and concurrent class loading.
9. Compile a real **Java 17+ agent JAR**, proving chained transformations with equal-length string constants.
10. Test **two different manifests**: capability enabled (31 assertions) and capability disabled (9 assertions), verified for a total of **40/40 PASS on OpenJDK 24**.
11. Design safe, low-overhead instrumentation that does not trigger class-loading cycles or break production JVMs.

**Currency note:** This lesson is based on Java SE 26/JDK 26 and JVM TI 26.0.0; the code compiles with `javac --release 17` and runs on OpenJDK 24. Do not copy legacy Java 6 articles as if they reflect the current runtime. Long-standing yet **still-supported** APIs such as `premain` and the five-parameter `transform` overload are covered accurately within their current compatibility scope; the main example deliberately uses the six-parameter overload with `Module`.

## 2. What is an Instrumentation agent?

`java.lang.instrument` belongs to module **`java.instrument`**. An agent is code permitted to intercept class file bytes and, where applicable, apply bytecode modifications when a class is defined or reloaded. An agent is typically packaged in a JAR with an entry point invoked by the JVM with an `Instrumentation` instance.

Startup execution flow:

```text
java -javaagent:agent.jar -cp application-classes MainClass
                   |
                   v
    manifest Premain-Class -> Agent.premain(args, instrumentation)
                   |
                   v
    register ClassFileTransformer(s)
                   |
                   v
    JVM loads classes / redefines / retransforms
                   |
                   v
    transform(...) callbacks
```

**An agent JAR is not an ordinary classpath library.** Merely having a JAR containing an agent class without the proper activation mechanism will not automatically run `premain`. `-javaagent` runs the agent **before** application `main`, letting the agent register transformers before target classes load.

### 2.1. Two main entry points

| Launch mode | Manifest attribute | Entry method | Timing |
| --- | --- | --- | --- |
| `-javaagent:agent.jar` at JVM start | `Premain-Class` | `public static void premain(String, Instrumentation)` | Before application `main` |
| Attach to a running JVM if JVM/deployment permits | `Agent-Class` | `public static void agentmain(String, Instrumentation)` | After JVM startup |
| Agent bundled in an executable JAR supporting launcher-agent | `Launcher-Agent-Class` | `agentmain` | Before application `main` |

Oracle's Java SE 26 `java.lang.instrument` package spec still supports all three mechanisms. However, **dynamic agent loading** is constrained by runtime policy; on current HotSpot, explicit opt-in involves `-XX:+EnableDynamicAgentLoading`. This lesson avoids dynamic attach so it neither requires elevated privileges nor touches external JVMs, choosing `-javaagent` in an **isolated test JVM**.

### 2.2. Minimal agent interface

```java
public final class ExampleAgent {
    public static void premain(
            String args, Instrumentation instrumentation) {
        // Validate capability, register transformers.
    }
}
```

This is a snippet: it requires importing `java.lang.instrument.Instrumentation`, manifest `Premain-Class: ExampleAgent`, and building a JAR. There is no normal `new Instrumentation()` call to create an implementation yourself; the JVM supplies this object when starting the agent.

## 3. Two transformer groups determined at registration time

The `java.lang.instrument.ClassFileTransformer` interface defines the `transform(...)` callback. A transformer must be **registered** via `Instrumentation.addTransformer` before the JVM invokes it.

### 3.1. Registering without retransformation support

```java
inst.addTransformer(transformer);
inst.addTransformer(transformer, false);
```

In terms of capability, these two calls are identical: the transformer is **retransformation-incapable**. It can be called when a new class loads and when a class is **redefined**, yet **never** during `retransformClasses`. Do not say it "runs only once per JVM": it still receives callbacks for multiple classes on load/redefine matching its filter, and a class can be redefined multiple times.

### 3.2. Registering with retransformation support

```java
if (inst.isRetransformClassesSupported()) {
    inst.addTransformer(transformer, true);
}
```

Snippet, with `inst` received from `premain`/`agentmain`. `canRetransform=true` places the transformer in the group eligible to be called again on retransformation. If the JVM configuration **lacks** the capability, calling `addTransformer(..., true)` throws `UnsupportedOperationException`.

**Do not confuse these two points:**
- `canRetransform=true` **does not trigger** a retransform by itself.
- `retransformClasses(SomeClass.class)` is the explicit request to retransform an already-loaded class.

### 3.3. Capability requires both manifest and VM

Agent manifest for the supported example:

```text
Manifest-Version: 1.0
Premain-Class: RtAgent
Can-Retransform-Classes: true
```

Agent manifest for the **unsupported** example:

```text
Manifest-Version: 1.0
Premain-Class: RtNoCapAgent
Can-Retransform-Classes: false
```

Per the `java.lang.instrument` package spec, the default when the attribute is absent is **`false`**. Do not infer from a JVM's general "support for hotswap" that the running agent has been granted `retransformClasses` permission: **manifest** and **VM support** must both hold.

`isRetransformClassesSupported()` returns a consistent value within a single JVM instance, yet it does not mean every class in the JVM can be retransformed.

### 3.4. Distinguishing retransform and redefine capabilities

| Capability | Check | Manifest |
| --- | --- | --- |
| Retransformation | `isRetransformClassesSupported()` | `Can-Retransform-Classes: true` |
| Redefinition | `isRedefineClassesSupported()` | `Can-Redefine-Classes: true` |
| Native method prefix | `isNativeMethodPrefixSupported()` | `Can-Set-Native-Method-Prefix: true` |

These are **independent capabilities**, not enabled together via a single attribute. An agent with retransform capability does not automatically have redefine capability. In our fixture's two manifests, we toggle only `Can-Retransform-Classes`.

## 4. Load, redefine, retransform: three distinct events

| Event | Trigger | Retransformation-incapable callback | Retransformation-capable callback |
| --- | --- | --- | --- |
| **Initial load/define** | `ClassLoader.defineClass` or equivalent JVM mechanism | **Yes** | **Yes** |
| **Redefinition** | `Instrumentation.redefineClasses` / JVM TI | **Yes** | **Yes** |
| **Retransformation** | `Instrumentation.retransformClasses` / JVM TI | **Not called again**; prior output reused | **Yes** |

This ordering does not change if a transformer is registered before or after a transformer in the **other group**. Registration order applies only within each capability group.

### 4.1. Redefinition actively supplies new class bytes

`redefineClasses(new ClassDefinition(...))` accepts complete classfile bytes supplied by the caller. It fits scenarios needing replacement by a differently compiled file, such as a debugger supporting fix-and-continue. It depends on the separate `Can-Redefine-Classes` capability. Transformers from both groups are invoked during redefinition.

**Retransformation** differs: the application passes only `Class<?>...`, and the JVM starts from the original/last-redefined bytes and re-runs the pipeline per the rules. It does not ask the caller for a `ClassDefinition`.

### 4.2. Never use retransform to "reload Java source"

`retransformClasses` does not recompile `.java` files, automatically read a new JAR from disk, or modify source code. The JVM re-runs the pipeline on **classfile bytes** already tracked by the class-management subsystem under `Instrumentation`/JVMTI rules. To apply new behavior, a transformer must actively emit valid bytes per contract.

## 5. Callback order by group — not purely by registration time

The Java SE 26 `ClassFileTransformer` Javadoc specifies **four groups** (when both Java and native JVMTI transformers exist):

1. Retransformation-**incapable Java** transformers.
2. Retransformation-**incapable native** transformers.
3. Retransformation-**capable Java** transformers.
4. Retransformation-**capable native** transformers.

Within **each group**, transformers run in add order. Across multiple transformers, a callback's non-null `byte[]` output becomes the next callback's `classfileBuffer` input. If a callback returns `null`, the bytes pass through unchanged.

An example deliberately reversing registration timing:

```java
instrumentation.addTransformer(capable, true);   // Registered first.
instrumentation.addTransformer(incapable, false); // Registered second.
```

**When the target loads**, callbacks still run **incapable before capable** due to grouping rules, not capable first. The fixture asserts this exact order via an event list.

### 5.1. Visualizing the transformation chain

Suppose the initial class file contains a `CONSTANT_Utf8`:

```text
ORIGIN01
```

The incapable transformer changes `ORIGIN01` → `STAGE101`. The capable transformer changes `STAGE101` → `RESULT01`.

```text
Initial load
  RtTarget.class raw constant: ORIGIN01
             |
             v
  incapable (canRetransform=false)
  ORIGIN01 -> STAGE101                 [called once]
             |
             v
  capable (canRetransform=true)
  STAGE101 -> RESULT01                 [called once]
             |
             v
  RtTarget.result() returns RESULT01
```

When calling `retransformClasses(RtTarget.class)`:

```text
First retransformation
  JVM starts from initial class definition
             |
             v
  incap output STAGE101 is REUSED      [callback NOT invoked]
             |
             v
  capable sees STAGE101 again           [callback invoked]
  STAGE101 -> RESULT02
             |
             v
  RtTarget.result() returns RESULT02
```

Calling it again:

```text
Second retransformation
  JVM again supplies STAGE101 from reused incapable output
             |
             v
  capable sees STAGE101 (NOT RESULT02)
  STAGE101 -> RESULT03
             |
             v
  RtTarget.result() returns RESULT03
```

This is the most critical takeaway: **the capable transformer does not receive `RESULT01`/`RESULT02` from its previous capable pass**, and the incapable transformer does not re-run. Seeing `STAGE101` as input on every retransformation in our runnable fixture proves the specification in action.

## 6. Rules for handling bytes: never mutate the input array

The callback receives `classfileBuffer` as a `byte[]`.

Per the `ClassFileTransformer` Javadoc:
- If making no change, **return `null`**.
- If modifying, allocate a **new `byte[]`**, copy the input data, edit the copy, and return the copy.
- **Never mutate the input `classfileBuffer`** supplied by the JVM.
- Output must be a valid classfile (format, constant pool, references, and reload restrictions).
- Never rename the class to a different class inside the payload.
- Never let transformer code trigger recursive loading of the class being transformed, especially core JDK classes.

Standard pattern:

```java
@Override
public byte[] transform(Module module, ClassLoader loader,
        String className, Class<?> beingRedefined,
        ProtectionDomain domain, byte[] classfileBuffer)
        throws IllegalClassFormatException {
    if (!"demo/Target".equals(className)) {
        return null;                  // Skip all other classes.
    }
    byte[] copy = classfileBuffer.clone();
    // Edit only the copy using a verified class-file parser.
    return copy;
}
```

This is a **snippet**, requiring `ClassLoader`, `ProtectionDomain`, and `IllegalClassFormatException` imports (`Module` is in `java.lang`) inside a `ClassFileTransformer` implementation. In production projects, use a bytecode transformation library capable of producing valid, verifiable classfiles; **never treat arbitrary byte-string replacement in a file as a general instrumentation technique**.

### 6.1. Why does the fixture patch only a single equal-length UTF-8 constant?

To keep the runnable example pure JDK without pulling in ASM/Byte Buddy dependencies, the fixture uses a **small constant-pool parser** that locates an exact `CONSTANT_Utf8` entry and replaces **8 ASCII bytes with 8 ASCII bytes**. It:
- Never modifies magic/header/class name.
- Never changes constant-pool sizes or indices.
- Never changes methods, fields, or method signatures.
- Clones the input before editing.
- Targets only a single lesson-controlled class `RtTarget`.
- Rejects if the marker is missing or duplicated.
- Is not a full production classfile parser/rewriter library.

This is a **test-fixture design**, not advice to copy a homemade parser into production agents. In production, verify bytecode with JDK/ASM/Byte Buddy matching the target JDK and test classfile versions, `StackMapTable`, modules, and class loaders.

## 7. Both `transform` overloads remain valid in Java SE 26

`ClassFileTransformer` provides:

**Overload with `Module` (Java 9+, recommended when module awareness is needed):**

```java
byte[] transform(Module module, ClassLoader loader, String className,
        Class<?> classBeingRedefined, ProtectionDomain protectionDomain,
        byte[] classfileBuffer);
```

**Overload without `Module` (five parameters, still supported):**

```java
byte[] transform(ClassLoader loader, String className,
        Class<?> classBeingRedefined, ProtectionDomain protectionDomain,
        byte[] classfileBuffer);
```

These two snippets are abbreviated signatures, not a standalone compilable Java interface. Key Java SE 26 facts:
- The six-parameter method is `default`; if an implementation does not override it, it **delegates to the five-parameter overload**.
- The five-parameter method is also `default`; if not overridden, it returns `null` by default.
- A transformer should override **at least one** overload.
- The fixture intentionally uses the **five-parameter** overload for `incapable` to test compatibility forwarding, and the **six-parameter** overload for `capable` to verify `Module` is supplied.

### 7.1. Callback parameters

| Parameter | At initial load | At redefine/retransform | Notes |
| --- | --- | --- | --- |
| `module` | Module containing the defined class | Corresponding module of that class | 6-arg overload |
| `loader` | Defining loader (may be `null` for bootstrap) | Defining loader | Never assume always system loader |
| `className` | Internal binary name, normally slash-separated | Same | E.g., `java/util/List`; may be `null` in special cases |
| `classBeingRedefined` | **`null`** | Non-null target `Class<?>` | Distinguishes callback phase |
| `protectionDomain` | Protection domain of the class | Associated domain | Do not abuse to grant privileges |
| `classfileBuffer` | Bytes at that phase | Bytes along retransform/redefine pipeline | Do not mutate |

For default-package class `RtTarget`, `className` is `"RtTarget"`. For `com.example.Target`, the internal name uses slashes: `"com/example/Target"`. If a transformer filters with the wrong name format, it misses the target or worse, modifies the wrong class.

### 7.2. Non-null `classBeingRedefined` does not mean exclusively retransform

On initial load, this field is `null`. During **either redefine or retransform**, it holds the `Class<?>` being processed. To know which operation is happening, track pipeline/trigger state in the agent rather than inferring from `classBeingRedefined != null` that it must be retransform.

## 8. What does retransformation re-invoke?

The `Instrumentation.retransformClasses(Class<?>... classes)` process per Java SE 26:
1. The JVM starts from the bytes used for initial class definition or the most recent **redefinition**.
2. For every **incapable transformer**, the JVM reuses its result from the previous load/redefine transform **without calling its callback**.
3. For every **capable transformer**, the JVM calls its callback again in group order.
4. The JVM verifies the resulting class file after the pipeline and installs the new definition if valid.

Common misunderstandings:
- Never assume `classfileBuffer` comes from the "most recent retransform" already transformed by capable transformers.
- Never assume the bytes provided by the JVM on retransform are **byte-for-byte identical** to the `.class` file on disk: constant pool order/entries, attributes, and member ordering may have been normalized by the VM within spec limits.
- Never rely on raw input offsets or hashes from the first load as immutable identifiers across retransform passes.
- Ensure output remains **valid when applied repeatedly** and stays within schema limits.

### 8.1. Registering a new transformer after a class has already loaded

A transformer registered **after a class has been defined** is not retroactively called back in time. When calling `retransformClasses`:
- A **newly added incapable** transformer receives no retransform callback; it has no prior transformation output to "reuse".
- A **newly added capable** transformer can be invoked in the subsequent retransform pass.

Therefore, if an agent attaches after application startup and must modify already-loaded classes, it needs retransformation capability and capable transformers, or an explicit redefinition plan. Do not call `addTransformer(..., false)` expecting `retransformClasses` to invoke every transformer including incapable ones.

### 8.2. "Idempotent" at two levels

A well-behaved transformer should:
- Produce identical output given **the same input and configuration**.
- Avoid injecting extra logging calls, fields, or instructions unchecked on every pass.
- Detect when bytes are already marked instrumented to avoid duplicate instrumentation.
- Work cleanly given that incapable output is reused while capable callbacks run multiple times.

The fixture converts `STAGE101` to `RESULT01`/`02`/`03` **deliberately using callback counts** to make each pass observable. Production agents collecting metrics/tracing must not depend on callback invocation counts this way; output must be determined solely by explicit configuration and bytecode schema.

## 9. Limits of class redefinition/retransformation

Current JVM TI `RetransformClasses` allows modifying method bodies, the constant pool, and certain attributes within limits; it **does not** permit arbitrarily:
- Adding, removing, or renaming fields or methods.
- Changing method signatures.
- Changing class modifiers.
- Changing superclass or interfaces/inheritance.
- Changing `NestHost`, `NestMembers`, `Record`, or `PermittedSubclasses` attributes.

Restrictions may relax in future Java versions, yet in Java SE 26/JVMTI 26 these limits apply. If a transformer emits an invalid schema, the JVM may throw `UnsupportedOperationException` or a related error; do not design an agent to "hot-add fields" via retransformation unless a specific version/spec permits it.

### 9.1. `isModifiableClass` is distinct from capability checks

`inst.isModifiableClass(target)` reports whether the JVM can replace the class's definition given its class kind/capabilities, yet you still need `inst.isRetransformClassesSupported()` when using `retransformClasses`.

- Primitive classes such as `int.class` are **not modifiable**.
- Array classes such as `String[].class` are **not modifiable**.
- An ordinary class such as `RtTarget` **can be modifiable**, as verified by the fixture on OpenJDK 24.
- Certain JVM classes and hidden/non-modifiable classes have restrictions; never blindly retransform all of `getAllLoadedClasses`.
- For an unmodifiable target, `retransformClasses` can throw `UnmodifiableClassException`.

### 9.2. Does not re-run static initializers or reset fields

When retransformation succeeds:
- Static field values remain intact.
- The JVM **does not re-run class initializers**.
- Existing instances retain their prior field values.
- **New** method invocations run the updated method body.
- If a method has an active stack frame, the old frame finishes using the old bytecode; subsequent invocations use the updated bytecode.

The fixture verifies `RtTarget.initializeCount == 1` and `instance.number() == 7` across two retransformations; the same instance returns `RESULT01`, `RESULT02`, and `RESULT03` sequentially from the updated method code.

### 9.3. Atomicity when retransforming multiple classes

`retransformClasses(A.class, B.class)` gives the JVM the opportunity to apply coordinated updates in a single operation. Per the Java SE 26 `Instrumentation` docs, if an exception occurs during the operation, **no classes are retransformed**. Do not infer from this that the agent gets transactional rollback of arbitrary side effects caused inside callbacks (logging, counters, external state). Keep callbacks minimal in side effects and handle failures cleanly.

## 10. Callbacks returning `null`, returning bytes, or throwing exceptions

Per the `ClassFileTransformer` Javadoc:
- `return null`: no byte changes; the chain continues.
- `return newByteArray`: the chain uses the new bytes.
- Throwing an uncaught exception (even `IllegalClassFormatException`): the JVM still attempts to call subsequent transformers; the transformation effect for that callback is equivalent to `return null`.
- `IllegalClassFormatException` cleanly reports invalid input class files, yet **is not a "stop all transformers" button**.
- If the final pipeline output is an invalid class file, class load/redefine/retransform may fail during JVM verification/installation.
- `premain` **differs from callbacks**: if `premain` throws an uncaught exception at startup, the JVM may abort before application `main`.

### 10.1. Fixture simulating a failing transformer

After the first retransformation, the fixture registers two additional **capable** transformers:
1. `failing`: receives `RESULT03`, intentionally throws `IllegalClassFormatException`.
2. `noChange`: is still invoked, observes `RESULT03`, and returns `null`.

Observed outcomes:
- `failingHits == 1`.
- `nullHits == 1`.
- `nullSawThirdResult == true`.
- `RtTarget.result() == RESULT03`.

This proves that **a transformer throwing an exception does not automatically stop subsequent callbacks**, and `return null` does not erase a valid transformation from an earlier transformer.

### 10.2. Never use exceptions for normal control flow

In production agents:
- Use `return null` when a class does not match or needs no rewriting.
- Catch exceptions specific to class formatting/bytecode libraries; log bounded diagnostics and never dump raw classfile bytes.
- Use `IllegalClassFormatException` when detecting invalid input rather than as a way to skip normal classes.
- Never mask instrumentation bugs that produced an invalid class.
- Never rely on agent exceptions to "disable" a class or bypass policy controls.
- Design callbacks for concurrent execution without recursive class loading.

## 11. Transformer lifecycle and concurrency

### 11.1. `removeTransformer`

`Instrumentation.removeTransformer(transformer)`:
- Returns `true` if a matching registration was found and removed.
- Returns `false` if no matching instance was present to remove.
- If the same instance was registered multiple times, it removes the **most recent** matching registration, so never register the same instance twice.
- In a multithreaded JVM, a callback **can still arrive after `removeTransformer` returns** due to concurrent class loading.

**Never assume** `removeTransformer` automatically restores the original bytecode of already-loaded classes. To strip instrumentation from existing classes, you need a valid retransform/redefine strategy respecting capable/incapable ordering and unsupported runtimes.

### 11.2. Never hold a global lock inside a callback

Class loading involves locks and sensitive initialization phases. A transformer causing recursive class loading (especially of core JDK classes) can trigger `LinkageError` or class circularity. Never invoke arbitrary application business logic inside `transform`. Safe pattern:
- Filter `className` very early.
- Return `null` immediately for non-targets.
- Never perform network or disk I/O inside callbacks.
- Never call code requiring loading the class currently being transformed.
- Minimize allocations and synchronization.
- Use safe sampling and error counters independent of the full application stack.
- Avoid transforming JDK classes unless genuinely needed and thoroughly tested.

### 11.3. Module and classloader awareness

One class name can appear in multiple class loaders. In applications with plugins or frameworks, `"com/example/Service"` from two loaders can be two separate classes.

A solid filter checks:
- `className` (internal slash form).
- `loader`, which can be `null` for the bootstrap loader.
- `module` in the modern overload.
- `protectionDomain` when security policy requires it.
- `classBeingRedefined` and method support state.
- Core classes needed by the transformer itself.

Do not match classes broadly via substring checks like `name.contains("Service")`.

## 12. Test harness — a real runnable Java agent (Java 17+)

### 12.1. Why use two transformers and a constant-pool patch?

The goal is to prove **callback rules** directly without hiding outcomes behind an instrumentation framework. The fixture uses only standard JDK tooling:
- `RtAgent.java`: stores `Instrumentation`; creates `incapable`/`capable`/`failing`/`null` transformers and a parser patching UTF-8 constants.
- `RtTarget.java`: test class loaded after `premain`, whose `result()` initially returns `ORIGIN01`, with a static initializer and an instance field.
- `RtDriver.java`: explicitly invokes `RtAgent.retransform(RtTarget.class)` twice and checks 31 assertions.
- `rt-agent.mf`: enables capability `true`.
- JDK `jar` to package the agent JAR.

Code runs in **an isolated test JVM**. The agent modifies only the test-owned `RtTarget` and performs no network/file I/O inside `transform`. All string markers are **8 ASCII bytes**, avoiding constant-pool length or schema changes.

### 12.2. `RtAgent.java` — complete source

```java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.IllegalClassFormatException;
import java.lang.instrument.Instrumentation;
import java.nio.charset.StandardCharsets;
import java.security.ProtectionDomain;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;

public final class RtAgent {
    private static Instrumentation instrument;
    static final AtomicInteger incapableHits = new AtomicInteger();
    static final AtomicInteger capableHits = new AtomicInteger();
    static final AtomicInteger failingHits = new AtomicInteger();
    static final AtomicInteger nullHits = new AtomicInteger();
    static final List<String> events = new CopyOnWriteArrayList<>();
    static volatile boolean initialClassWasNull;
    static volatile boolean everyRetransformClassWasTarget = true;
    static volatile boolean modernModuleCallbackSeen;
    static volatile boolean nullSawThirdResult;

    private static final ClassFileTransformer incapable =
            new ClassFileTransformer() {
                // The five-argument transform is still supported in Java 17+.
                // The default six-argument overload forwards to it.
                @Override
                public byte[] transform(
                        ClassLoader loader, String name, Class<?> previous,
                        ProtectionDomain protectionDomain, byte[] bytes)
                        throws IllegalClassFormatException {
                    if (!"RtTarget".equals(name)) return null;
                    int n = incapableHits.incrementAndGet();
                    events.add("incap:" + (previous == null ? "load" : "again")
                            + ":ORIGIN01");
                    initialClassWasNull = previous == null;
                    if (n != 1)
                        throw new IllegalClassFormatException(
                                "incapable transformer should not run again");
                    return ClassPatch.replaceUtf8(
                            bytes, "ORIGIN01", "STAGE101");
                }
            };

    private static final ClassFileTransformer capable =
            new ClassFileTransformer() {
                @Override
                public byte[] transform(
                        Module module, ClassLoader loader, String name,
                        Class<?> previous, ProtectionDomain domain, byte[] bytes)
                        throws IllegalClassFormatException {
                    if (!"RtTarget".equals(name)) return null;
                    modernModuleCallbackSeen = module != null;
                    int n = capableHits.incrementAndGet();
                    if (previous == null && n != 1)
                        throw new IllegalClassFormatException("unexpected load");
                    if (previous != null && !"RtTarget".equals(
                            previous.getSimpleName()))
                        everyRetransformClassWasTarget = false;
                    events.add("cap:" + (previous == null ? "load" : "retransform")
                            + ":STAGE101");
                    String result = switch (n) {
                        case 1 -> "RESULT01";
                        case 2 -> "RESULT02";
                        case 3 -> "RESULT03";
                        default -> throw new IllegalClassFormatException(
                                "unexpected extra callback: " + n);
                    };
                    return ClassPatch.replaceUtf8(
                            bytes, "STAGE101", result);
                }
            };

    private static final ClassFileTransformer failing =
            new ClassFileTransformer() {
                @Override
                public byte[] transform(
                        Module module, ClassLoader loader, String name,
                        Class<?> previous, ProtectionDomain domain, byte[] bytes)
                        throws IllegalClassFormatException {
                    if (!"RtTarget".equals(name)) return null;
                    failingHits.incrementAndGet();
                    events.add("throw:RESULT03");
                    if (!ClassPatch.hasUtf8(bytes, "RESULT03"))
                        throw new AssertionError("unexpected input");
                    throw new IllegalClassFormatException(
                            "deliberate exception, test only");
                }
            };

    private static final ClassFileTransformer noChange =
            new ClassFileTransformer() {
                @Override
                public byte[] transform(
                        Module module, ClassLoader loader, String name,
                        Class<?> previous, ProtectionDomain domain, byte[] bytes) {
                    if (!"RtTarget".equals(name)) return null;
                    nullHits.incrementAndGet();
                    nullSawThirdResult = ClassPatch.hasUtf8(bytes, "RESULT03");
                    events.add("null:RESULT03");
                    return null;
                }
            };

    public static void premain(String options, Instrumentation inst) {
        instrument = inst;
        if (!inst.isRetransformClassesSupported())
            throw new IllegalStateException(
                    "Use an agent manifest with Can-Retransform-Classes: true");
        // Deliberately register capable BEFORE incapable.
        // Java transform GROUP order must still place incapable first.
        inst.addTransformer(capable, true);
        inst.addTransformer(incapable, false);
    }

    public static boolean supported() {
        return instrument.isRetransformClassesSupported();
    }

    public static boolean isModifiable(Class<?> type) {
        return instrument.isModifiableClass(type);
    }

    public static boolean targetLoaded(Class<?> type) {
        for (Class<?> loaded : instrument.getAllLoadedClasses())
            if (loaded == type) return true;
        return false;
    }

    public static void installPostLoadFailureAndNull() {
        instrument.addTransformer(failing, true);
        instrument.addTransformer(noChange, true);
    }

    public static void retransform(Class<?> type) throws Exception {
        instrument.retransformClasses(type);
    }

    public static boolean cleanup() {
        return instrument.removeTransformer(noChange)
                && instrument.removeTransformer(failing)
                && instrument.removeTransformer(capable)
                && instrument.removeTransformer(incapable);
    }

    public static boolean noDuplicateToRemove() {
        return !instrument.removeTransformer(capable);
    }
}

final class ClassPatch {
    private ClassPatch() {}

    private static int unsignedTwo(byte[] bytes, int pos) {
        return ((bytes[pos] & 0xff) << 8) | (bytes[pos + 1] & 0xff);
    }

    static boolean hasUtf8(byte[] source, String expected) {
        return locateUtf8(source, expected) >= 0;
    }

    static byte[] replaceUtf8(byte[] source, String oldText, String newText) {
        byte[] from = oldText.getBytes(StandardCharsets.US_ASCII);
        byte[] to = newText.getBytes(StandardCharsets.US_ASCII);
        if (from.length != to.length)
            throw new IllegalArgumentException(
                    "fixture requires equal-length UTF8 constant");
        int start = locateUtf8(source, oldText);
        if (start < 0)
            throw new IllegalArgumentException(
                    "fixture constant not found: " + oldText);
        byte[] copy = source.clone(); // NEVER mutate JVM-owned input!
        System.arraycopy(to, 0, copy, start, to.length);
        return copy;
    }

    private static int locateUtf8(byte[] data, String sought) {
        byte[] expected = sought.getBytes(StandardCharsets.US_ASCII);
        if (data.length < 10) throw new IllegalArgumentException("class too short");
        int magic = ((data[0] & 0xff) << 24) | ((data[1] & 0xff) << 16)
                | ((data[2] & 0xff) << 8) | (data[3] & 0xff);
        if (magic != 0xCAFEBABE)
            throw new IllegalArgumentException("not a class file");
        int count = unsignedTwo(data, 8);
        int at = 10;
        int found = -1;
        for (int i = 1; i < count; ++i) {
            int tag = data[at++] & 0xff;
            switch (tag) {
                case 1 -> {
                    int length = unsignedTwo(data, at);
                    at += 2;
                    if (length == expected.length) {
                        boolean equal = true;
                        for (int b = 0; b < length; b++) {
                            if (data[at + b] != expected[b]) {
                                equal = false;
                                break;
                            }
                        }
                        if (equal) {
                            if (found != -1)
                                throw new IllegalArgumentException(
                                        "duplicate constant not expected");
                            found = at;
                        }
                    }
                    at += length;
                }
                case 3, 4, 9, 10, 11, 12, 17, 18 -> at += 4;
                case 5, 6 -> {
                    at += 8;
                    i++; // long and double occupy two constant-pool indices
                }
                case 7, 8, 16, 19, 20 -> at += 2;
                case 15 -> at += 3;
                default -> throw new IllegalArgumentException(
                        "unsupported constant-pool tag " + tag);
            }
        }
        return found;
    }
}
```

### 12.3. `RtTarget.java`

Test class loaded **after the agent has been registered**. All method and field names remain unchanged across retransformations.

```java
public final class RtTarget {
    public static int initializeCount;
    static {
        initializeCount++;
    }
    private int number = 7;

    public String result() {
        return "ORIGIN01";
    }

    public int number() {
        return number;
    }
}
```

### 12.4. `RtDriver.java`

Driver proving both callback groups, non-cumulative inputs, `return null`/exceptions, static state, and cleanup. Assertions print `PASS` directly without relying on nondeterministic JVM log values.

```java
import java.util.List;

public final class RtDriver {
    private static int passed;

    static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    public static void main(String[] args) throws Exception {
        check("manifest-and-vm-retransform-supported", RtAgent.supported());
        check("primitive-is-not-modifiable", !RtAgent.isModifiable(int.class));
        check("array-is-not-modifiable",
                !RtAgent.isModifiable(String[].class));

        RtTarget instance = new RtTarget();
        check("target-loaded-from-app-classpath",
                RtAgent.targetLoaded(RtTarget.class));
        check("target-class-is-modifiable",
                RtAgent.isModifiable(RtTarget.class));
        check("initial-load-rewrote-to-result01",
                "RESULT01".equals(instance.result()));
        check("target-initialized-once", RtTarget.initializeCount == 1);
        check("existing-instance-state-seven", instance.number() == 7);
        check("incapable-called-once-on-load",
                RtAgent.incapableHits.get() == 1);
        check("capable-called-once-on-load",
                RtAgent.capableHits.get() == 1);
        check("class-being-redefined-null-on-load",
                RtAgent.initialClassWasNull);
        check("new-module-aware-callback-invoked",
                RtAgent.modernModuleCallbackSeen);
        check("noncap-before-cap-despite-reversed-registration",
                RtAgent.events.equals(List.of(
                        "incap:load:ORIGIN01",
                        "cap:load:STAGE101")));

        RtAgent.retransform(RtTarget.class);
        check("result02-after-first-retransform",
                "RESULT02".equals(instance.result()));
        check("incapable-not-called-on-retransform",
                RtAgent.incapableHits.get() == 1);
        check("capable-called-again-on-retransform",
                RtAgent.capableHits.get() == 2);
        check("retransform-received-nonnull-class",
                RtAgent.everyRetransformClassWasTarget);
        check("incapable-previous-output-reused",
                RtAgent.events.equals(List.of(
                        "incap:load:ORIGIN01",
                        "cap:load:STAGE101",
                        "cap:retransform:STAGE101")));
        check("static-initializer-not-rerun",
                RtTarget.initializeCount == 1);
        check("same-instance-keeps-existing-field",
                instance.number() == 7);

        RtAgent.installPostLoadFailureAndNull();
        RtAgent.retransform(RtTarget.class);
        check("result03-after-second-retransform",
                "RESULT03".equals(instance.result()));
        check("incapable-still-called-only-once",
                RtAgent.incapableHits.get() == 1);
        check("capable-called-exactly-three",
                RtAgent.capableHits.get() == 3);
        check("throwing-transformer-was-called",
                RtAgent.failingHits.get() == 1);
        check("later-null-return-transformer-was-called",
                RtAgent.nullHits.get() == 1);
        check("later-transformer-saw-result03",
                RtAgent.nullSawThirdResult);
        check("all-callbacks-in-expected-order",
                RtAgent.events.equals(List.of(
                        "incap:load:ORIGIN01",
                        "cap:load:STAGE101",
                        "cap:retransform:STAGE101",
                        "cap:retransform:STAGE101",
                        "throw:RESULT03",
                        "null:RESULT03")));
        check("second-retransform-not-cumulative",
                "RESULT03".equals(new RtTarget().result()));
        check("static-state-remains-once",
                RtTarget.initializeCount == 1);
        check("remove-transformers-succeeds", RtAgent.cleanup());
        check("remove-again-returns-false",
                RtAgent.noDuplicateToRemove());
        System.out.println("passed=" + passed);
    }
}
```

### 12.5. Manifest for the `true`-capability agent

Save `rt-agent.mf` (with a trailing blank line):

```text
Manifest-Version: 1.0
Premain-Class: RtAgent
Can-Retransform-Classes: true

```

**Do not put this attribute in a random text file and only run `java -cp`.** It must reside in the **main manifest of the JAR passed to `-javaagent`**.

### 12.6. Build and run in Windows PowerShell

Place all three `.java` files and `rt-agent.mf` in a dedicated test folder. PowerShell (without Maven):

```powershell
New-Item -ItemType Directory -Force agent-classes,app-classes | Out-Null

javac --release 17 -encoding UTF-8 -d agent-classes RtAgent.java
javac --release 17 -encoding UTF-8 -cp agent-classes -d app-classes RtTarget.java RtDriver.java

jar cfm rt-agent.jar rt-agent.mf -C agent-classes .

java "-javaagent:rt-agent.jar" -cp "rt-agent.jar;app-classes" RtDriver
```

On Windows, the classpath separator is a **semicolon** `;`. The `jar` command packages all generated agent classes, including anonymous transformer classes and `ClassPatch`, into the JAR. `RtTarget`/`RtDriver` stay in `app-classes`.

### 12.7. Build and run on Linux/macOS

```bash
mkdir -p agent-classes app-classes

javac --release 17 -encoding UTF-8 -d agent-classes RtAgent.java
javac --release 17 -encoding UTF-8 -cp agent-classes -d app-classes RtTarget.java RtDriver.java

jar cfm rt-agent.jar rt-agent.mf -C agent-classes .

java -javaagent:rt-agent.jar -cp "rt-agent.jar:app-classes" RtDriver
```

On Linux/macOS, the classpath separator is a **colon** `:`. The agent JAR is placed on the classpath so `RtDriver` can reference `RtAgent` in the test; in production, separate shared APIs cleanly between the agent and application.

### 12.8. Verified stdout on OpenJDK 24

```text
PASS manifest-and-vm-retransform-supported
PASS primitive-is-not-modifiable
PASS array-is-not-modifiable
PASS target-loaded-from-app-classpath
PASS target-class-is-modifiable
PASS initial-load-rewrote-to-result01
PASS target-initialized-once
PASS existing-instance-state-seven
PASS incapable-called-once-on-load
PASS capable-called-once-on-load
PASS class-being-redefined-null-on-load
PASS new-module-aware-callback-invoked
PASS noncap-before-cap-despite-reversed-registration
PASS result02-after-first-retransform
PASS incapable-not-called-on-retransform
PASS capable-called-again-on-retransform
PASS retransform-received-nonnull-class
PASS incapable-previous-output-reused
PASS static-initializer-not-rerun
PASS same-instance-keeps-existing-field
PASS result03-after-second-retransform
PASS incapable-still-called-only-once
PASS capable-called-exactly-three
PASS throwing-transformer-was-called
PASS later-null-return-transformer-was-called
PASS later-transformer-saw-result03
PASS all-callbacks-in-expected-order
PASS second-retransform-not-cumulative
PASS static-state-remains-once
PASS remove-transformers-succeeds
PASS remove-again-returns-false
passed=31
```

**Result:** Compiled with `javac --release 17` and executed with `java -javaagent`; all **31/31 assertions PASS**.

### 12.9. Explaining the tested callback timeline

| Moment | Incapable callback | Capable callback | `result()` method |
| --- | --- | --- | --- |
| Initial load | Call 1: `ORIGIN01` → `STAGE101` | Call 1: `STAGE101` → `RESULT01` | `RESULT01` |
| Retransform 1 | **Not called**; reuses `STAGE101` | Call 2: `STAGE101` → `RESULT02` | `RESULT02` |
| Add 2 capable transformers | No retroactive callback | Wait for next retransform | `RESULT02` |
| Retransform 2 | **Not called**; reuses `STAGE101` | Call 3: `STAGE101` → `RESULT03`; then failure and null handlers | `RESULT03` |
| `removeTransformer` | Does not auto-undo bytes | Does not auto-undo bytes | Current result does not automatically revert |

Exact event list:
```text
incap:load:ORIGIN01
cap:load:STAGE101
cap:retransform:STAGE101
cap:retransform:STAGE101
throw:RESULT03
null:RESULT03
```

These events are asserted via `List.equals` in the driver, not guessed log dumps. The test also confirms:
- Final incapable count is `1`.
- Final capable count is `3`.
- Failure count is `1` and null-return transformer count is `1`.
- `classBeingRedefined == null` at load, non-null at retransform.
- Six-parameter `Module` callback was received.
- Static initializer did not re-run.
- Instance field value `7` was preserved.
- Primitive and array classes are unmodifiable.
- `removeTransformer` succeeded and a repeated call returned `false`.

## 13. Negative test — JAR without retransformation enabled

Never write code assuming `isRetransformClassesSupported() == true`. Java SE 26 still treats this as an **optional capability**. To verify this, a second fixture uses manifest:

```text
Manifest-Version: 1.0
Premain-Class: RtNoCapAgent
Can-Retransform-Classes: false

```

With this manifest on the tested runtime:
- `isRetransformClassesSupported() == false`.
- `addTransformer(transformer, false)` remains valid.
- `addTransformer(transformer, true)` throws `UnsupportedOperationException`.
- `retransformClasses(RtNoCapAgent.class)` throws `UnsupportedOperationException`.
- `removeTransformer` still works.
- `isRedefineClassesSupported() == false` because that capability was not granted.
- All checks leave application classes unmodified.

### 13.1. `RtNoCapAgent.java`

```java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;

public final class RtNoCapAgent {
    private static int passed;
    private static boolean executed;

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + name);
        System.out.println("PASS " + name);
        passed++;
    }

    public static void premain(String args, Instrumentation inst)
            throws Exception {
        check("manifest-without-capability-reports-false",
                !inst.isRetransformClassesSupported());
        check("no-redefine-capability-without-manifest",
                !inst.isRedefineClassesSupported());
        ClassFileTransformer transformer = new ClassFileTransformer() {};
        inst.addTransformer(transformer, false);
        check("incapable-registration-works", true);
        boolean failedCapable = false;
        try {
            inst.addTransformer(transformer, true);
        } catch (UnsupportedOperationException expected) {
            failedCapable = true;
        }
        check("capable-registration-rejected",
                failedCapable);
        boolean rejectedRetransform = false;
        try {
            inst.retransformClasses(RtNoCapAgent.class);
        } catch (UnsupportedOperationException expected) {
            rejectedRetransform = true;
        }
        check("retransform-call-rejected",
                rejectedRetransform);
        check("incapable-transformer-can-be-removed",
                inst.removeTransformer(transformer));
        check("second-removal-returns-false",
                !inst.removeTransformer(transformer));
        check("capability-answer-is-stable",
                !inst.isRetransformClassesSupported());
        executed = true;
        System.out.println("agentPassed=" + passed);
    }

    public static boolean completed() {
        return executed && passed == 8;
    }
}
```

### 13.2. `RtNoCapMain.java`

```java
public final class RtNoCapMain {
    public static void main(String[] args) {
        if (!RtNoCapAgent.completed())
            throw new AssertionError("agent checks were not executed");
        System.out.println("PASS no-capability-main-confirmed");
        System.out.println("totalPassed=9");
    }
}
```

### 13.3. Building and running the negative test

Windows PowerShell, run in the folder containing the two `.java` files and `rt-nocap.mf`:

```powershell
New-Item -ItemType Directory -Force nocap-classes | Out-Null

javac --release 17 -encoding UTF-8 -d nocap-classes RtNoCapAgent.java RtNoCapMain.java
jar cfm rt-nocap.jar rt-nocap.mf -C nocap-classes .

java "-javaagent:rt-nocap.jar" -cp "rt-nocap.jar" RtNoCapMain
```

Linux/macOS:

```bash
mkdir -p nocap-classes
javac --release 17 -encoding UTF-8 -d nocap-classes RtNoCapAgent.java RtNoCapMain.java
jar cfm rt-nocap.jar rt-nocap.mf -C nocap-classes .
java -javaagent:rt-nocap.jar -cp "rt-nocap.jar" RtNoCapMain
```

### 13.4. Verified stdout

```text
PASS manifest-without-capability-reports-false
PASS no-redefine-capability-without-manifest
PASS incapable-registration-works
PASS capable-registration-rejected
PASS retransform-call-rejected
PASS incapable-transformer-can-be-removed
PASS second-removal-returns-false
PASS capability-answer-is-stable
agentPassed=8
PASS no-capability-main-confirmed
totalPassed=9
```

**Result:** **9/9 assertions PASS**, Java 17 source on OpenJDK 24. Both programs combined achieved **40/40 PASS**. Note that Java SE 26 does not mandate that every JVM supports retransformation; the `true`-manifest scenario needs a capable VM, while the `false` scenario verifies the unsupported branch.

## 14. Callback matrix for common registration patterns

| Transformer | Registration | Class load | Redefine | Retransform |
| --- | --- | --- | --- | --- |
| `A` | `addTransformer(A)` | Callback | Callback | **No callback**, prior output may be reused |
| `B` | `addTransformer(B, false)` | Callback | Callback | **No callback**, prior output may be reused |
| `C` | `addTransformer(C, true)` | Callback | Callback | **Callback** |
| `D` | Not registered | No callback | No callback | No callback |
| `E` | Added `true` after target loaded | No retroactive load callback | If future redefine | On next retransform |
| `F` | Added `false` after target loaded | No retroactive load callback | If future redefine | **No callback** |
| `G` | Removed via `removeTransformer` | Possible in-flight callback due to race | Not expected for new events | Not expected for new events |

In the retransform column for `A`/`B`, "prior output may be reused" applies when they participated in the **last load/redefine** of the class. Never invent prior output if a transformer was added after the class loaded and was never invoked for that class.

### 14.1. Order is not global "registration order" overall

`capable` was added before `incapable`, yet at load time:
```text
incapable -> capable
```

With 2 incapable `I1, I2` and 2 capable `C1, C2`:
```text
I1 -> I2 -> C1 -> C2
```

assuming those per-group add orders and no native transformers; if native JVMTI transformers exist, the two native groups interleave per Java SE 26 spec. On retransform, `I1`/`I2` are not called and their cached results are reused, followed by calling `C1`/`C2`.

## 15. Difference between "callback was invoked" and "bytes were modified"

A transformer can be invoked yet perform no transformation:
- Does not match `className`, returns `null`.
- Class already has the target instrumentation, returns `null`.
- Input is abnormal, throws `IllegalClassFormatException`.
- Policy allows it, yet no instrumentation is needed for this phase.
- Transformer receives non-null `classBeingRedefined` and declines rewriting to preserve state.

Thus **callback count does not equal the number of transformed classes**, and retransform request count does not equal modified method bodies.

A telemetry agent needs at least two counters:
- `transform_callbacks_total`: callbacks invoked, categorized by phase/class group.
- `transform_changes_total`: callbacks that actually returned valid bytes differing from input.

These are illustrative metric names, not counters created automatically by the JVM. Never count `return null` cases as "class modified".

## 16. Errors and exceptions to handle

| Error / situation | Origin | How to interpret / resolve |
| --- | --- | --- |
| `UnsupportedOperationException` on add `true` | VM/agent lacks retransform capability | Check manifest + JVM capability |
| `UnsupportedOperationException` on retransform | Capability `false` or unsupported change | Check support/schema |
| `UnmodifiableClassException` | Class cannot be modified | Check `isModifiableClass` and class-kind limits |
| `ClassFormatError` | Output classfile is invalid | Verify bytes/parser/frames/constant pool |
| `NoClassDefFoundError` | Class name inside bytes is wrong | Verify classfile internal name |
| `UnsupportedClassVersionError` | Output bytecode version incompatible with JDK | Compile/emit matching class file version |
| `ClassCircularityError` | Loading cycle | Minimize dependencies in `transform` |
| `LinkageError` | Class linking/resolution failure | Check classloader/module/bytecode |
| `IllegalClassFormatException` from callback | Callback reports invalid input | Does not stop whole pipeline; log root cause |
| `NullPointerException` | `null` class / class array / transformer | Validate caller input |
| Transformer exception on load | Bug in callback code | JVM still tries remaining transforms; load may eventually fail |
| Agent `premain` exception | Startup entry point failed | JVM aborts before application `main` |

### 16.1. Unmodifiable ≠ transformer incapability

- `isModifiableClass(A.class) == false`: class `A` itself cannot be retransformed or redefined.
- `isRetransformClassesSupported() == false`: VM/agent configuration does not grant the operation.
- `addTransformer(T, false)`: transformer `T` **is not invoked** in retransform callbacks.

These three concepts **are not interchangeable**. A modifiable class still cannot be retransformed if the agent lacks capability. An incapable transformer can still transform a modifiable class during **load/redefine**.

### 16.2. Never catch errors and silently ignore all failures

A production agent should:
- Log concisely: class name, phase, transformer version, exception type; never dump raw bytecode.
- Include a controllable circuit breaker/bypass if a transformer fails repeatedly.
- Check schemas and test on the **exact JDK/provider** used in runtime.
- Distinguish agent startup failures, callback failures, JVM verification errors, and application code errors.
- Avoid trying to modify core classes while callbacks depend on those same core classes.
- Apply clear fail-safe policies: observation-only instrumentation may skip gracefully, whereas security-critical policy must never silently ignore failures and report success.

## 17. Scoping transformers safely

### 17.1. Match target classes precisely

Intentional filter example:

```java
if (!"com/example/Target".equals(className)) {
    return null;
}
```

If a runtime holds multiple versions of the same class in different `ClassLoader`s, also filter by loader/module. Never use loose substring matches like `name.contains("Target")` that accidentally instrument libraries, the JDK, or other agents.

### 17.2. Keep callbacks small, thread-safe, and non-reentrant

- Transformers run inside the sensitive class-loading pipeline.
- Callbacks may run concurrently from multiple threads; shared mutable counters/configs must be thread-safe.
- In-flight callbacks can still arrive after `remove`.
- Never intentionally load the class being transformed via reflection inside the callback.
- Never run application request logic or network calls inside `transform`.
- Never hold a global lock that can deadlock with class-loader locks.
- Never instrument bootstrap/JDK classes without thorough evaluation.
- Respect `Module`/`ClassLoader`/`ProtectionDomain` product boundaries.

### 17.3. Verify multi-agent ordering

A Java command line may include multiple `-javaagent:...` flags; `premain` normally starts in command-line order. However, transformer chaining still obeys **capability grouping and per-group registration order**, not merely agent-name order. When multiple agents modify the same method, test the **entire agent chain**, confirm which instrumentation runs first, and avoid duplicate probes.

### 17.4. Never treat retransform as a free operation

Retransformation incurs JVM coordination, class parsing/verification, and CPU cost. Calling retransform across thousands of classes repeatedly can spike latency or CPU. Design with:
- Exact target class selection.
- `isRetransformClassesSupported()` / `isModifiableClass()` checks.
- Debouncing configuration changes.
- Batching interdependent classes while avoiding repeated full scans.
- Rate limits, health metrics, and a rollback strategy.
- Awareness of JIT deoptimization or other VM-specific runtime costs.
- Never calling retransform from inside a callback on the class currently being transformed.

## 18. Checklist for debugging an agent that behaves unexpectedly

### Scenario A — capable transformer receives no retransform callback

1. Verify the JVM launched with the right agent JAR.
2. Verify the JAR's main manifest contains `Premain-Class` and `Can-Retransform-Classes: true`.
3. Log/check `inst.isRetransformClassesSupported()`.
4. Confirm `addTransformer(t, true)` was called rather than the one-arg overload.
5. Confirm `retransformClasses(targetClass)` was actually invoked.
6. Confirm `isModifiableClass(targetClass)`.
7. Verify internal slash-separated `className` and classloader identity.
8. Look for early errors/`return null`/bypasses in the filter.
9. Check whether the class was already unloaded or is an unsupported class kind on the VM.
10. Test on the exact JDK and classpath/modular setup.

### Scenario B — incapable transformer is called only once

If you see a callback at initial load and none on `retransformClasses`, that **is the correct behavior** for `canRetransform=false`. Do not try to "fix" it by registering the same instance twice; decide whether the agent actually needs a capable transformer and enable the capability deliberately when warranted.

### Scenario C — transformations double up after multiple passes

Check whether you are:
- Taking bytes containing a prior capable pass's output and injecting probes again?
- Failing to check an instrumented marker inside the class?
- Registering the same transformer instance multiple times?
- Running multiple Java agents and native transformers?
- Confusing the latest redefinition's bytes with initial bytes?

Design transformations to be idempotent with respect to classfile input and config, and test across multiple load/retransform/redefine cycles.

### Scenario D — class fails to execute after retransform

Inspect:
- JVM TI schema limits, method/field signatures/attributes.
- Parser/ASM/bytecode generator compatibility with classfile major version.
- `StackMapTable`, constant pool indices, and invocation descriptors.
- `UnsupportedOperationException`, `ClassFormatError`, or `LinkageError`.
- Old method frames still executing (only new invocations use the new implementation).

Never blindly retry the same invalid bytes in production without fixing the root cause.

## 19. Common pitfalls

**1. Calling `addTransformer(t)` and assuming `t` is retransformation-capable.**  
False: the default is `false`.

**2. Adding `Can-Retransform-Classes: true` but forgetting to check JVM support.**  
The capability remains optional.

**3. Omitting manifest capability and calling `addTransformer(t, true)`.**  
Throws `UnsupportedOperationException`, as shown in the negative fixture.

**4. Assuming every transformer re-runs on `retransformClasses`.**  
Only capable callbacks run again; prior incapable outputs are reused.

**5. Assuming an incapable transformer runs exactly once in the JVM's lifetime.**  
It is still invoked on every relevant class load and redefinition.

**6. Reversing registration order and assuming capable always runs first.**  
Grouping places the incapable group before the capable group.

**7. Assuming a capable retransform receives the output of the immediately preceding capable pass.**  
Per spec it starts from initial/redefined bytes plus reused incapable outputs, not cumulatively like that.

**8. Assuming `classBeingRedefined != null` applies only to retransform.**  
It also occurs during redefine.

**9. Matching `className` with Java dot notation.**  
Callbacks receive internal slash form for packaged classes.

**10. Failing to handle `loader == null` for bootstrap classes.**  
Easily causes `NullPointerException` during class loading.

**11. Overriding only the 5-arg overload and thinking JDK 9+ no longer calls it.**  
The 6-arg overload defaults to forwarding to it; 5-arg remains supported.

**12. Overriding neither overload and expecting transformation.**  
The default implementation returns `null`.

**13. Mutating `classfileBuffer` directly.**  
Violates contract; you must copy and return new bytes.

**14. Returning `null` to "delete the class".**  
`null` means **leave the class bytes unchanged** in that callback.

**15. Throwing `IllegalClassFormatException` expecting the callback chain to halt.**  
The JVM still invokes subsequent callbacks.

**16. Assuming a transformer exception always aborts startup.**  
Callback exceptions differ from uncaught `premain` exceptions.

**17. Adding a new field/method via retransformation.**  
Invalid under current JVM TI restrictions.

**18. Expecting static fields/constructor state to reset automatically on retransform.**  
The JVM does not re-run `<clinit>`.

**19. Assuming existing instances are recreated on retransform.**  
Existing fields/instances remain; new method invocations execute new code.

**20. Ignoring active stack frames.**  
Running frames finish on old bytecodes; only future invocations use new code.

**21. Treating `isModifiableClass == true` as replacing the capability check.**  
Both capability support and target modifiability are required.

**22. Attempting to retransform primitive/array classes.**  
Primitive and array classes are not modifiable.

**23. Adding an incapable transformer after class load and expecting `retransform` to run it.**  
Incapable transformers receive no retransform callbacks.

**24. Removing a transformer and expecting all classes to revert to original bytecode.**  
Removal does not undo already-applied class definitions.

**25. Not guarding against concurrent callbacks after removal.**  
Javadoc allows in-flight callbacks.

**26. Registering the same transformer instance multiple times.**  
Avoid doing so; `remove` only unregisters the most recent matching registration.

**27. Instrumenting core JDK classes that the agent itself needs to run.**  
Risks class circularity/linkage errors.

**28. Using a homemade classfile parser for arbitrary classes in production.**  
The fixture parser only demonstrates callbacks; production needs validated tools.

**29. Failing to test with manifest capability set to `false`.**  
Systems break when an agent runs without optional capabilities.

**30. Running an experimental retransform agent on an unauthorized production JVM.**  
Agents alter bytecode and impact security and performance; change approval is required.

## 20. Implementation and testing checklist

- [ ] Determine whether the agent starts via `-javaagent` or an authorized runtime attach policy.
- [ ] Ensure manifest `Premain-Class`/`Agent-Class` is accurate.
- [ ] When retransform is needed, manifest contains `Can-Retransform-Classes: true`.
- [ ] Check `isRetransformClassesSupported` before registering capable or calling retransform.
- [ ] Check `isModifiableClass` for each specific target.
- [ ] Never call retransform on primitive or array classes.
- [ ] Classify transformers: incapable and capable.
- [ ] Understand group ordering including native transformers.
- [ ] Document callback behavior for load/redefine/retransform.
- [ ] Use `transform(Module, ...)` when module awareness is needed.
- [ ] Filter `className`/`classLoader`/`module` accurately; avoid broad matches.
- [ ] Return `null` for no-op; clone `byte[]` before modifying.
- [ ] Verify classfile validity and schema restrictions.
- [ ] Never add fields/methods or change signatures/inheritance via retransformation.
- [ ] Keep callbacks thread-safe, non-blocking, and free of recursive class loads.
- [ ] Test initial transform and at least two retransform passes.
- [ ] Test that incapable callbacks do not re-run and prior outputs are reused.
- [ ] Test that capable input does not accumulate prior capable pass outputs.
- [ ] Test that exceptions/`return null` do not cut off the chain by themselves.
- [ ] Test that static initializers and instance state do not reset.
- [ ] Test registration removal and concurrency/race assumptions.
- [ ] Test disabled capability in a separate JAR manifest.
- [ ] Never assume every class across the JVM is modifiable.
- [ ] Run all tests in an isolated JVM, never on a prod service.
- [ ] Provide logging, rollback/rate-limit/incident response for agent deployments.
- [ ] Use only JDK 26/JVM TI 26 and currently applicable APIs per the Special Note.

## 21. Self-check questions

**1. When is a transformer considered retransformation-capable?**  
When added via `addTransformer(t, true)` and supported by the agent/VM capability.

**2. Is `addTransformer(t)` equivalent to `true`?**  
No, it is equivalent to `false`.

**3. What does the manifest need for retransformation?**  
`Can-Retransform-Classes: true`, plus JVM support.

**4. Does `isRetransformClassesSupported` change between calls in the same JVM?**  
No; the spec states the result is stable within a JVM instance.

**5. Does an incapable transformer run at initial load?**  
Yes, if registered and the class is not excluded by the filter.

**6. Does an incapable transformer run again on retransform?**  
No, the JVM reuses its previous output if it participated in the pipeline.

**7. Does a capable transformer run on retransform?**  
Yes, when `retransformClasses` reaches callbacks with proper registration and capability.

**8. When both incapable and capable exist, which group runs first?**  
Incapable before capable, interleaved with native groups per spec.

**9. Why does a capable transformer added first still run after an incapable one?**  
Because callback grouping orders by capability first, not purely registration chronology.

**10. When is `classBeingRedefined == null`?**  
When the callback is triggered by initial class load/definition; non-null on redefine/retransform.

**11. Do class names in `transform` use slashes or dots?**  
Internal slash form, e.g., `java/util/List`.

**12. What does the 6-arg callback do by default if only the 5-arg overload is overridden?**  
Forwards to the 5-arg method.

**13. What does returning `null` from a callback mean?**  
Do not alter bytecode in that callback.

**14. Does one callback throwing an exception stop all remaining transformers?**  
No; the JVM continues calling remaining callbacks.

**15. Can retransformation add a new method?**  
No, under current JVM TI restrictions.

**16. Does retransformation re-run static initializers?**  
No.

**17. Do existing instances lose their field values on retransform?**  
No.

**18. Does an active frame run the new method bytes immediately on retransform?**  
No, active frames continue executing old code; new invocations use new code.

**19. Does `removeTransformer` undo prior transformations?**  
Not automatically.

**20. Which classes are always unmodifiable?**  
Primitive and array classes.

**21. In the fixture, how many times did the incapable callback run?**  
Once at initial load; zero times during both retransformations.

**22. How many times did the capable callback run?**  
Three times: load, retransform 1, retransform 2.

**23. Why was the capable transformer's input `STAGE101` all three times?**  
Because the incapable output `STAGE101` is reused by the JVM; previous capable passes do not accumulate.

**24. In the fixture, what values did the method return sequentially?**  
`RESULT01`, `RESULT02`, `RESULT03`.

**25. When the manifest is `false`, what does `addTransformer(true)` throw?**  
`UnsupportedOperationException`.

**26. How many total assertions were executed across both JARs?**  
**31 + 9 = 40**, all PASS on OpenJDK 24 in the test run.

## 22. Official Java SE 26 / JVM TI 26 references

- [Oracle Java SE 26 — `ClassFileTransformer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): two kinds of transformers, four-group callback ordering, chaining, `null`/exception behavior, and both overloads.
- [Oracle Java SE 26 — `Instrumentation`](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): `addTransformer`, `isRetransformClassesSupported`, `retransformClasses`, `isModifiableClass`, `removeTransformer`, lifecycle.
- [Oracle Java SE 26 — `java.lang.instrument` package spec](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/package-summary.html): `-javaagent`, `premain`/`agentmain`, agent manifest attributes, security.
- [Oracle JDK 26 — JAR File Specification](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html): manifest syntax/attributes.
- [JVM Tool Interface 26.0.0 — `RetransformClasses`](https://download.java.net/java/early_access/jdk26/docs/specs/jvmti.html): classfile update restrictions, active stack frames, atomic multi-class retransformation, and class file load hook.
- [Oracle Java SE 26 — `ClassDefinition`](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): payload for `redefineClasses`.
- [Oracle Java SE 26 — `IllegalClassFormatException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/IllegalClassFormatException.html): callback-reported class file issues.
- [Oracle Java SE 26 — `UnmodifiableClassException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/UnmodifiableClassException.html): class cannot be modified.
- [Oracle Java SE 26 — `Module`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html): module information supplied by the six-parameter callback overload.

**Conclusion:** Retransformation capability is chosen **when registering a transformer** and requires both the agent manifest and JVM support. At load/redefine time, both capable and incapable transformers may run; at retransform time, the JVM **reuses incapable output without invoking callbacks**, while **re-invoking capable transformers** starting from the original/redefined class (without accumulating prior capable passes). Callback ordering follows capability groups rather than add order alone. Writing safe transformers means keeping bytes valid, never mutating inputs, avoiding schema changes, checking capabilities/target classes, and testing repeatedly in an isolated JVM before deployment.
