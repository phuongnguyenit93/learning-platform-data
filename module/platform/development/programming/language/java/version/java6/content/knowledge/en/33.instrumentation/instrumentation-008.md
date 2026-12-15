# Native Method Prefix and Usage Scope in Java Instrumentation (Java 17+)

## 1. Summary: what problem does native prefix solve?

A Java agent can use `ClassFileTransformer` to inject bytecode for timing, call counting, or tracing into **ordinary Java methods**. However, a method declared with the `native` keyword has no Java bytecode body to instrument. It is an entry point into native code through the **Java Native Interface (JNI)**. To add Java-side logging or metrics *around a JNI call*, a specialized tool can generate a **Java wrapper method** and rename the original native declaration so the wrapper delegates to it.

Renaming the native declaration can prevent the JVM from finding the matching JNI symbol or registered function under the old name. **Native method prefix** in `java.lang.instrument.Instrumentation` addresses that narrow scenario: if normal native resolution fails, the JVM can **retry using a prefix** registered alongside the `ClassFileTransformer`.

Two primary APIs:

- `boolean Instrumentation.isNativeMethodPrefixSupported()`: whether the JVM in the current agent configuration supports this capability.
- `void Instrumentation.setNativeMethodPrefix(ClassFileTransformer transformer, String prefix)`: declares the prefix used by a **registered transformer** when converting a native method into a wrapper + renamed native method.

**Do not misunderstand:** calling `setNativeMethodPrefix` **does not** edit bytecode, **does not** generate wrappers automatically, **does not** patch native libraries, **does not** load `.dll`/`.so` files, and **does not** automatically profile all native methods. It affects only *fallback handling during JNI native method resolution*.

This lesson belongs to the **Instrumentation** group in the Java 6 module, yet uses only APIs still applicable on **Java 17, Java 21, and Java 25**. Complete examples compile with `javac --release 17`. The underlying mechanism remains documented in Oracle Java 17/25 Javadocs; early introduction does not mean the feature was removed.

### Objectives

After this lesson, you can explain native wrappers, both JNI native resolution styles, the `Can-Set-Native-Method-Prefix` manifest requirement, transformer lifecycle, exceptions, already-loaded class limits, multi-agent ordering, testing approaches, and when to choose other observability tools.

## 2. Three concepts to keep separate

| Component | Role | Does not do by itself |
| --- | --- | --- |
| `ClassFileTransformer` | Receives classfile bytes before class definition; may return new bytes if rewriting. | Does not link JNI libraries or grant native prefixes. |
| `Instrumentation.setNativeMethodPrefix` | Informs the JVM of a transformer's prefix to retry native resolution when normal lookup fails. | Does not convert a native declaration into a Java wrapper or write native code. |
| JNI native library | Provides the native function for Java native methods, via automatic name lookup or `RegisterNatives`. | Does not automatically add Java metrics/tracing wrappers. |

Example: a Java application declares `native int read(int id)`. If the application simply wants to invoke the native library properly, it needs the right JNI library, signatures, and `System.loadLibrary`/`System.load` — **not `setNativeMethodPrefix`**. Only when an agent **intentionally restructures the method** to add a Java wrapper does native prefixing become relevant.

### 2.1. Why not inject code directly into a native method?

A Java method:

```java
int plus(int a, int b) {
    return a + b;
}
```

has a `Code` attribute in the class file; a transformer can rewrite its bytecode while honoring verifier/stack-map constraints. By contrast:

```java
native int read(int id);
```

contains no Java instructions. Execution resides in the native library and JNI binding. There is no Java body where a tool can "insert a line before `return`". An agent must *alter the Java-level method structure* or use a profiler/JVMTI/native tracing at another layer.

### 2.2. A native prefix precedes the **method name**

With prefix `$NP362$`, the transformed native method is named `$NP362$read` — placed **before** `read`. Documentation refers to an "appended prefix" in the sense of prepending a prefix to the name, not adding a suffix at the end.

An overly generic prefix like `wrapped_` easily collides with existing methods or symbols; choose a distinctive string consistent between your transformer code and `setNativeMethodPrefix`. There is no single "default prefix" across all agents.

## 3. Before and after wrapping a native method

### 3.1. Before transformation

Suppose the original class is:

```java
package sample;

public final class NativeApi {
    public native int read(int id);
}
```

**This is illustrative source only, not a standalone runnable program.** Calling `read` requires a native library supplying or registering the corresponding JNI function. A readable export name might look like `Java_sample_NativeApi_read`. Real JNI export names follow JNI *name mangling* and overload signature rules; do not hand-assemble C names solely from this simplified example.

### 3.2. Structure a transformer may emit at class-load time

A **conceptually equivalent** Java-level representation, not full transformer source:

```java
package sample;

public final class NativeApi {
    public int read(int id) {
        long start = System.nanoTime();
        try {
            return $NP362$read(id);
        } finally {
            long elapsed = System.nanoTime() - start;
            Metrics.observe(elapsed);
        }
    }

    private native int $NP362$read(int id);
}
```

**Pseudocode explaining the mechanism only**, because `Metrics`, the JNI implementation, and bytecode rewriting are not supplied here. Never compile/run this snippet or fabricate stdout for it.

From this transformation:
- `read` becomes a **Java wrapper** with bytecode capable of recording metrics.
- `$NP362$read` is the **new native declaration** emitted by the transformer, still lacking a bytecode body.
- The underlying native implementation can retain the original `read` name/binding.
- The JVM must know that if it cannot locate a native implementation for the prefixed name, it may **retry with the unprefixed name**.

Do not merely rename text in Java source hoping JNI figures it out; the class file must be valid, with method flags, descriptors, and wrapper calls generated accurately by the transformer.

### 3.3. Native resolution after wrapping

```text
At class definition time:
  ClassFileTransformer:
    native read(int id)
      -> Java wrapper read(int id)
      -> native $NP362$read(int id)

When native $NP362$read requires linking:
  Step 1: normal JNI lookup/registration
     method($NP362$read) -> nativeImplementation($NP362$read)
  If that fails and the transformer registered a prefix:
  Step 2: prefix-aware fallback
     method($NP362$read) -> nativeImplementation(read)

If the native function is compatible:
  Java wrapper read -> $NP362$read -> native implementation read
```

**Ordering is critical:** normal resolution happens first; prefix fallback is considered only after normal resolution fails. Calling `setNativeMethodPrefix` does not guarantee that any particular native method will resolve cleanly.

## 4. Two JNI method-linking mechanisms

### 4.1. Automatic JNI lookup

A native library can export JNI functions following automatic naming rules. For class `sample.NativeApi` and method `read`, readable conceptual names look like:

```text
Java method                 JNI export/function (illustrative)
read(int)                   Java_sample_NativeApi_read
$NP362$read(int)            Java_sample_NativeApi_$NP362$read
```

Special characters in real JNI exports undergo **mangling** per the specification; the table illustrates the name difference conceptually.

When the JVM knows the prefix tied to a transformer, it can attempt automatic lookup under the renamed name, then retry without the prefix. If the native library still exports the function for `read`, JNI can link without rebuilding the library with the agent's name.

### 4.2. Explicit `RegisterNatives`

A native library may also call `RegisterNatives` to map Java native method names/signatures to native function pointers:

```text
Original registered name: read
JNI signature:           (I)I
Function pointer:        nativeImplRead

After class transformation:
  read(int)         is a Java wrapper, no longer native
  $NP362$read(int)  is the native method

When normal mapping does not match,
the JVM can retry the prefixed Java name:
  $NP362$read(int) <-> nativeImplRead
```

Per Oracle Javadoc, `setNativeMethodPrefix` supports fallback for both `RegisterNatives` and automatic resolution, yet **the two mechanisms are not identical operations**. The diagram illustrates semantics rather than runnable C/JNI code.

**Consequence:** before diagnosing `UnsatisfiedLinkError`, determine whether the library uses `RegisterNatives` or exported JNI symbols, and whether the target class was actually wrapped by the transformer.

### 4.3. Normal lookup wins if present

Normal resolution wins whenever a matching native function is found. Therefore, if an agent's prefix collides with an existing native method or symbol, the JVM may bind unexpectedly or cause conflicts. Choose an agent-unique prefix and test end-to-end to prevent collisions.

## 5. `Instrumentation` API and Java agent lifecycle

### 5.1. Obtaining `Instrumentation` from the JVM

`Instrumentation` is an interface in package `java.lang.instrument`, module `java.instrument`. The JVM passes it to the Java agent via:

```java
public static void premain(String agentArgs, Instrumentation inst) {
    // Register transformer, check capability, and configure prefix.
}
```

Snippet only, not standalone. For a startup agent, the JAR manifest must declare `Premain-Class`, and the app runs with:

```bash
java -javaagent:my-agent.jar -cp classes Main
```

Never call `new Instrumentation()` or cast arbitrary objects to gain class-modification privileges. On some JVMs `agentmain` exists for attach/dynamic loading, subject to runtime and security policies. For restructuring methods prior to class loading, **startup `-javaagent` is easier to control and test**.

### 5.2. Two main APIs

```java
boolean supported = inst.isNativeMethodPrefixSupported();
if (supported) {
    inst.setNativeMethodPrefix(transformer, "$NP362$");
}
```

**Snippet:** `transformer` must be the **exact object instance registered** via `inst.addTransformer(transformer, ...)`, not merely another instance of the same class.

`isNativeMethodPrefixSupported()` is an **optional** capability; within one JVM instantiation, repeated calls return a consistent result per Javadoc. If `false`, do not call `setNativeMethodPrefix` assuming native wrapping still works; the agent must degrade or fail initialization cleanly.

### 5.3. Agent JAR manifest

Main manifest:

```text
Manifest-Version: 1.0
Premain-Class: NativePrefixAgent
Can-Set-Native-Method-Prefix: true
```

Exact attribute name: **`Can-Set-Native-Method-Prefix`**; it is a manifest entry, not a Java system property. When omitted or set to `false`, the capability is not requested by default.

**Separate capabilities:**
- `Can-Set-Native-Method-Prefix: true` requests native-prefix support.
- `Can-Retransform-Classes: true` requests retransform capability.
- `Can-Redefine-Classes: true` requests redefine capability.

None of them automatically grants the other two. Even when the manifest says `true`, **the JVM may still not support the optional capability**, so code must verify the actual runtime boolean.

### 5.4. Order: `addTransformer` → `setNativeMethodPrefix`

```java
ClassFileTransformer transformer = /* already-created instance */;
inst.addTransformer(transformer, false);

if (inst.isNativeMethodPrefixSupported()) {
    inst.setNativeMethodPrefix(transformer, "$NP362$");
}
```

Snippet inside `premain`. Passing an unregistered transformer to `setNativeMethodPrefix` throws `IllegalArgumentException`. `addTransformer(..., false)` specifies a transformer **without retransform callbacks**, which does not prevent using the native-prefix manifest attribute.

`removeTransformer(transformer)` unregisters the transformer, though multithreaded class loading means in-flight callbacks can still arrive afterward. Real transformers must be thread-safe and guard against races. Also avoid registering **the same transformer object multiple times** to prevent unpredictable sequences or prefix behavior.

### 5.5. `null` or empty-string prefix

`setNativeMethodPrefix(transformer, null)` or `setNativeMethodPrefix(transformer, "")` disables native resolution retry for that transformer. It **does not delete previously generated wrapper bytecode**, undo already-completed native bindings, or reload libraries. Do not disable the prefix while unresolved wrapped native methods still depend on it.

## 6. Exceptions and behavior when the JVM lacks support

| Condition | API behavior | Handling |
| --- | --- | --- |
| `transformer` argument is `null` | `NullPointerException` | Initialize transformer properly; never set prefix on `null`. |
| Unregistered transformer | `IllegalArgumentException` | Call `addTransformer` first with the exact instance. |
| `isNativeMethodPrefixSupported() == false` | `setNativeMethodPrefix` throws `UnsupportedOperationException` | Respect optional capability; disable feature or fail per policy. |
| `prefix` is `null` | Disables native resolution retry for transformer. | Use only to clear the setting, not to "auto-pick a prefix". |
| `prefix` is `""` | Equivalent to `null`. | Choose a non-empty prefix when fallback is needed. |
| Native implementation not found | May throw `UnsatisfiedLinkError` when linking/calling native method. | Inspect JNI library/ABI/symbol/signature/prefix/transformer. |
| Transformer produces invalid bytes | JVM class verification/definition may fail. | Check classfile validity and rewrite library. |

**Do not catch all errors and silently proceed** if mandatory native metrics are the tool's primary purpose. If native instrumentation is optional, log a structured message and continue normal Java metrics per policy.

## 7. Multiple transformers: each tool has its own prefix

Suppose three transformers run sequentially:

```text
Original native method:
   foo

Transformer A (prefix $A$):
   Java wrapper foo          -> native $A$foo

Transformer B (prefix $B$):
   Java wrapper $A$foo       -> native $B$$A$foo

Transformer C (prefix $C$):
   Java wrapper $B$$A$foo    -> native $C$$B$$A$foo
```

This models method names after each transformer wraps; if Transformer B skips wrapping, the outcome may be `$C$$A$foo`. Oracle Javadoc explains prefix stripping for **actually present intermediate wrappers**. There is no rule blindly prepending all prefixes from every agent onto every native method.

### Coordination principles

- Each `ClassFileTransformer` has its own prefix matching the string it uses for renamed native methods.
- Transform callbacks execute in registration order **within their respective group**; retransformation-capable/incapable and native JVMTI transformers have distinct groups per Javadoc.
- A transformer can observe class bytes already altered by an earlier transformer.
- `setNativeMethodPrefix` does not modify another transformer's bytecode and does not force agents to be mutually compatible.
- When combining profilers or coverage agents, test agent order, prefix collisions, target class load order, and actual JNI binding.
- Never assume changing `-javaagent` order between two environments is harmless.

### Why not use a short generic prefix for every tool?

A prefix like `wrapped_` can collide with existing methods or another tool's prefix. Normal JNI resolution runs before fallback, so a collision can bind to the wrong target. Use a distinctive tool-namespaced prefix kept consistent across the transformer and manifest lifecycle.

## 8. Runnable Java 17+ demo: capability probe

This example **needs only the JDK**, with no JNI native library or Byte Buddy/ASM. Two classes:
- `NativePrefixAgent.java`: receives `Instrumentation`, checks capability, registers a **no-op** transformer, checks exceptions, sets/disables the prefix, and removes the transformer.
- `NativePrefixApp.java`: simple application demonstrating `premain` runs before `main`.

**Clear distinction:** a no-op transformer returns `null`, **generating no Java wrapper or new native declaration**. Thus the demo output verifies **API and manifest behavior**, not live JNI linking fallback. Implementing a real wrapper requires a suitable bytecode-rewriting library and native toolchain; this guide does not fabricate stdout for that part.

### 8.1. Complete `NativePrefixAgent.java`

```java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;

public final class NativePrefixAgent {
    private static final String PREFIX = "$NP362$";

    public static void premain(String options, Instrumentation inst) {
        boolean supported = inst.isNativeMethodPrefixSupported();
        System.out.println("agent.supported=" + supported);

        ClassFileTransformer transformer = new ClassFileTransformer() {
            @Override
            public byte[] transform(Module module, ClassLoader loader,
                    String name, Class<?> type, ProtectionDomain domain,
                    byte[] bytes) {
                return null; // No class rewriting: capability demo only.
            }
        };

        if (supported) {
            boolean unregisteredRejected = false;
            try {
                inst.setNativeMethodPrefix(transformer, PREFIX);
            } catch (IllegalArgumentException expected) {
                unregisteredRejected = true;
            }
            if (!unregisteredRejected) {
                throw new AssertionError("unregistered transformer accepted");
            }
            System.out.println("agent.unregisteredRejected=" + unregisteredRejected);
        }

        inst.addTransformer(transformer, false);
        try {
            if (supported) {
                boolean nullRejected = false;
                try {
                    inst.setNativeMethodPrefix(null, PREFIX);
                } catch (NullPointerException expected) {
                    nullRejected = true;
                }
                if (!nullRejected) {
                    throw new AssertionError("null transformer accepted");
                }
                System.out.println("agent.nullRejected=" + nullRejected);

                inst.setNativeMethodPrefix(transformer, PREFIX);
                System.out.println("agent.prefixSet=true");

                inst.setNativeMethodPrefix(transformer, null);
                System.out.println("agent.prefixDisabled=true");
            } else {
                boolean unsupportedRejected = false;
                try {
                    inst.setNativeMethodPrefix(transformer, PREFIX);
                } catch (UnsupportedOperationException expected) {
                    unsupportedRejected = true;
                }
                if (!unsupportedRejected) {
                    throw new AssertionError("unsupported prefix accepted");
                }
                System.out.println("agent.unsupportedRejected=" + unsupportedRejected);
            }
        } finally {
            System.out.println("agent.transformerRemoved="
                    + inst.removeTransformer(transformer));
        }
    }
}
```

This code uses the modern `ClassFileTransformer.transform(Module, ClassLoader, String, Class<?>, ProtectionDomain, byte[])` API. Returning `null` follows the contract for **not modifying class bytes**. Both branches check `isNativeMethodPrefixSupported`, avoiding the assumption that a `true` manifest works on every JVM.

### 8.2. `NativePrefixApp.java`

```java
public final class NativePrefixApp {
    public static void main(String[] args) {
        System.out.println("app.started=true");
    }
}
```

The main application does not obtain `Instrumentation` itself. It simply runs after `premain` finishes, showing actual execution order in stdout.

### 8.3. Two manifests for capability testing

File **`native-on.mf`**:

```text
Manifest-Version: 1.0
Premain-Class: NativePrefixAgent
Can-Set-Native-Method-Prefix: true
```

File **`native-off.mf`**:

```text
Manifest-Version: 1.0
Premain-Class: NativePrefixAgent
Can-Set-Native-Method-Prefix: false
```

Save as UTF-8 with a **trailing newline**. Use `jar --create --manifest` to embed the manifest into `META-INF/MANIFEST.MF`. These are **main attributes of the agent JAR**, not environment variables or `-D...` system properties.

### 8.4. Compiling, packaging, and running

In PowerShell, create the output folder:

```powershell
New-Item -ItemType Directory -Force -Path classes | Out-Null
```

In bash/zsh:

```bash
mkdir -p classes
```

Then the JDK commands are identical:

```bash
javac --release 17 -encoding UTF-8 -d classes NativePrefixAgent.java NativePrefixApp.java
jar --create --file native-on.jar --manifest native-on.mf -C classes .
jar --create --file native-off.jar --manifest native-off.mf -C classes .
java -javaagent:native-on.jar -cp classes NativePrefixApp
java -javaagent:native-off.jar -cp classes NativePrefixApp
```

All tools come from JDK 17+ (`javac`/`jar`), requiring no Maven, Gradle, or C compiler. `java.instrument` is a separate JDK module; `java.base` provides foundational types like `Module` and `ProtectionDomain`. When authoring an agent as a named JPMS module, configure the module graph/`requires java.instrument;` to match your architecture; this demo runs on the standard classpath and agent JAR.

### 8.5. Verified stdout: manifest `true`

On **OpenJDK 24**, with the agent JAR having `Can-Set-Native-Method-Prefix: true`, the output has **7 lines**:

```text
agent.supported=true
agent.unregisteredRejected=true
agent.nullRejected=true
agent.prefixSet=true
agent.prefixDisabled=true
agent.transformerRemoved=true
app.started=true
```

These results were actually observed after:
- Compiling with `javac --release 17 -encoding UTF-8`.
- Building the JAR with `jar --create --manifest`.
- Running `java -javaagent:native-on.jar`.

`agent.unregisteredRejected=true` confirms `IllegalArgumentException` prior to `addTransformer`. `agent.nullRejected=true` confirms `null` transformer rejection. `agent.prefixSet=true` is printed only after setting succeeds; it **does not mean native code was wrapped**. `agent.prefixDisabled=true` proves the setting can be cleared. `agent.transformerRemoved=true` confirms removing the exact registered instance.

### 8.6. Verified stdout: manifest `false`

In a **separate JVM run with only this agent**, `Can-Set-Native-Method-Prefix: false` produces **4 lines**:

```text
agent.supported=false
agent.unsupportedRejected=true
agent.transformerRemoved=true
app.started=true
```

`agent.unsupportedRejected=true` confirms `UnsupportedOperationException`. The application still runs because the agent handles the optional capability gracefully without attempting to alter native code.

**JVM capability depends on the environment.** Even with a `true` manifest, an unsupported JVM may take the `false` branch. Never hardcode `"every Java 17/25 prints true"` in CI assertions. Both stdout listings above came from the **verified OpenJDK 24 environment**.

## 9. Demo limitations and requirements for testing real JNI fallback

The capability probe uses a **no-op** transformer, so no native methods are renamed. Testing full functionality requires a native library and bytecode rewriting:

1. Write a Java class with a native declaration and fixed signature.
2. Write a C/C++ JNI library exporting the function or calling `RegisterNatives` properly.
3. Use `javac -h` or the JNI specification to generate valid names/signatures; compile the native library for the target OS/architecture.
4. Use a transformer that genuinely rewrites class bytes **before initial class definition**: convert the original native declaration into a Java wrapper method and add the prefixed native declaration while preserving signature and access semantics.
5. In `premain`, register **that exact transformer** and set the **matching prefix** before the target class loads.
6. Invoke the wrapper and verify results/exceptions from the native implementation; confirm metrics are captured while behavior remains intact.
7. Negative tests: missing prefix, wrong native symbol, mismatched JNI signature, or unresolvable library must fail clearly.
8. Test across JDK vendors, OS/CPU architectures, and realistic agent orderings.

**Do not claim the demo above verified steps 2–7.** In the test environment used, no C compiler/native linker was invoked, so only the JDK-only capability API and exception paths were executed and verified.

### 9.1. Care with symbol names

JNI exports apply escaping to package, class, and method names and may require signature suffixes for overloads. The `Java_sample_NativeApi_read` illustration is simplified. **Never construct native exports simply by prepending/stripping `$NP362$` in C names.** Follow the JNI spec or configure `RegisterNatives` properly.

### 9.2. Class-load time and retransform restrictions

Creating wrappers may require adding/renaming methods and changing the `native` flag. On standard JVMs, `retransformClasses`/`redefineClasses` enforce **class structure limits** and do not guarantee altering method layouts or renaming/adding methods on already-loaded classes.

Therefore:
- If native wrapping is needed, **register the transformer at startup in `premain`** before the target class loads.
- `Can-Retransform-Classes`/`isRetransformClassesSupported` is a **separate** capability and does not override structural edit restrictions.
- `isModifiableClass` only indicates the class is eligible for permitted edits, **not** that new native methods can be added.
- Do not rely on dynamic attach to wrap native methods past initial definition without thorough testing.
- If a class has active stack frames, redefine/retransform and linkage rules can complicate behavior; already-resolved call sites are not magically retargeted.

## 10. When should you choose another tool?

| Need | Suitable choice | Native prefix needed? |
| --- | --- | --- |
| Measure timing of normal Java methods | `ClassFileTransformer`/Java APM instrumentation, JFR events. | No. |
| Monitor heap/threads/GC/basic JVM metrics | JMX/MXBean, JFR, appropriate exporter. | No. |
| Application tracing for HTTP/databases | OpenTelemetry SDK/Java agent, Micrometer for metrics. | Usually no. |
| Call a JNI native library | `System.loadLibrary`, matching JNI signatures, ABI. | No, unless renaming native methods. |
| Inject Java logging around a **native declaration** wrapped by a transformer | Java agent + transformer + native prefix fallback + JNI library. | Potentially needed. |
| Analyze C/native stack errors | Native debugger/OS profiler/JVMTI within supported scope. | Distinct from this API. |
| Call native functions via Foreign Function & Memory API | FFM interop, policies matching modern JDKs. | Does not automatically use JNI native prefixes. |
| Just inspect which JNI methods are invoked | Choose an observability/native tracing API designed for that goal and policy. | Not necessarily. |

**Never use native prefix as a workaround for `UnsatisfiedLinkError`** caused by missing `.dll`/`.so`, wrong CPU architecture, missing JNI exports, or wrong `java.library.path`. Fix the underlying native library and linking setup directly.

## 11. Security and impact of Java agents

An agent can transform classes broadly, observe sensitive data, and alter behavior. Therefore:

- Run only trusted Java agents with pinned/verified JAR provenance and dependencies.
- Never load agents of unknown origin into processes handling secrets.
- Scope transformers strictly to required class names, loaders, and modules.
- Avoid instrumenting core JDK classes needed by the transformer itself; class-loading recursion can cause `LinkageError`, circularity, or deadlocks.
- Never log JNI arguments, credentials, tokens, or customer data without authorization.
- Measure wrapper overhead; never perform heavy network exports or blocking I/O on every method call.
- Preserve expected return values, exceptions, synchronization, and timing semantics.
- Be careful that logging inside `finally` does not throw and mask a real native exception.
- Check thread safety, recursion guards, and per-classloader memory retention.
- Never turn on dynamic agent loading or disable modern JDK native-access safeguards merely to bypass production policies.
- Maintain a rollback plan and monitor startup errors; if `premain` fails, the JVM can abort startup.

**Native method prefix is strictly a JVM capability, not an authorization system.** Enabling it grants no privilege to arbitrarily patch native binaries or bypass security/OS protections.

## 12. Common errors and troubleshooting

| Symptom | Typical cause | Fix |
| --- | --- | --- |
| `isNativeMethodPrefixSupported() == false` | Manifest lacks capability or JVM does not support it. | Check JAR manifest, runtime, and fallback. |
| `setNativeMethodPrefix` throws UOE | Optional capability is `false`. | Do not call set; report feature unavailable. |
| `setNativeMethodPrefix` throws IAE | Transformer not yet registered. | Call `addTransformer` first with exact instance. |
| `setNativeMethodPrefix` throws NPE | `null` transformer. | Instantiate object properly. |
| Prefix is `null`/empty, native method fails to resolve | Prefix retry was disabled. | Set non-empty prefix at the right time. |
| Setting prefix succeeds yet no native metrics appear | No-op transformer or target not rewritten. | Inspect transform output, load order, and wrappers. |
| `UnsatisfiedLinkError` | Library not loaded, wrong JNI symbol/ABI/signature, or faulty prefix fallback. | Check native library first, then transformer/prefix. |
| `VerifyError` / `ClassFormatError` | Invalid classfile rewrite. | Check method flags, `Code` attr, stack maps/constant pool. |
| `UnmodifiableClassException` / `UnsupportedOperationException` on retransform | JVM/capability forbids requested structural edit. | Transform prior to initial load or choose another approach. |
| `ClassCircularityError` / `LinkageError` | Transformer triggers class-loading recursion. | Filter tightly; avoid dependencies on instrumented classes. |
| Multiple agents yield erratic behavior | Prefix/layer ordering clash. | Give each transformer a unique prefix; test exact ordering. |
| `removeTransformer` yet callbacks continue | Concurrent class-loading threads. | Write defensive, idempotent callbacks. |
| Client/product environments vary in JVM behavior | Optional capability varies by JVM vendor/OS. | Support matrix and fallback. |
| Native method wrapped yet args/returns wrong | Transformer broke signature/JNI mapping. | Verify signatures, call semantics, and native integration tests. |
| App startup fails after agent update | `premain` exception, broken manifest/JAR/rewrite. | Roll back agent and check diagnostics; do not blindly disable controls. |

**Recommended debugging sequence:** verify `-javaagent` loaded → inspect manifest `Premain-Class`/`Can-Set-Native-Method-Prefix` → log `isNativeMethodPrefixSupported` → verify `addTransformer` precedes `setNativeMethodPrefix` → check whether target class loaded beforehand → confirm `transform` returns new bytes → inspect native declarations and prefixed names → inspect JNI library/linking/signatures → test normal vs. fallback paths → test multi-agent ordering/semantics.

## 13. Recommended test suite for a real tool

| Test | Expected result |
| --- | --- |
| Agent JAR manifest `true` + supporting JVM | Supported `true`, setting prefix succeeds. |
| Manifest `false` or capability omitted | When only this agent runs, supported `false`; setting throws UOE. |
| Manifest `true` yet JVM denies | Supported `false`; clear fallback. |
| Unregistered transformer | IAE when supported is `true`. |
| `null` transformer | NPE. |
| `null`/empty prefix | Disables retry for transformer. |
| No-op transformer | Capability/prefix may be set without native wrapping occurring. |
| Transformer rewrites valid target class | Non-native wrapper and renamed native declaration emitted accurately. |
| Already-loaded target class | Do not assume retransform can add methods. |
| Automatic JNI symbol lookup | Falls back properly after normal lookup failure. |
| JNI `RegisterNatives` | Prefix fallback matches name/signature per contract. |
| Prefix collision | Does not mis-bind symbols or native methods. |
| Two or more Java agents | Prefixes layer by registration order; handles skipped wrappers. |
| Native exception/return | Wrapper preserves behavior; metrics do not mask errors. |
| Missing/wrong-arch native library | Fails cleanly without marking instrumentation successful. |
| Concurrent class loading | Transformer is thread-safe with no deadlocks. |
| JVM vendors / Java 17/21/25 | Optional capability and failover behave consistently. |
| Agent security / supply chain | Does not instrument outside allowlist; leaks no secrets. |
| Runtime overhead | Benchmarked/sampled; creates no memory leaks. |

**Separate your test suites:** Java capability tests run anywhere with just a JDK; JNI integration tests require a native compiler/linker and OS-matching native libraries. Never test unverified wrappers against production workloads.

## 14. FAQ

**1. Does `setNativeMethodPrefix` still exist in Java 17/25?** Yes, on `java.lang.instrument.Instrumentation`. It remains documented as an optional capability.

**2. Does it automatically inject bytecode into native methods?** No. Native methods have no Java bytecode body. A tool must emit a wrapper and renamed native declaration via a transformer.

**3. Is a real JNI library needed?** To prove fallback to a real native implementation, yes; to verify only the capability API, no.

**4. Why set the prefix per specific transformer?** Because each transformer may generate wrappers with its own name, and the JVM tracks multi-layer ordering.

**5. Can I set the prefix before `addTransformer`?** No, it throws `IllegalArgumentException` if the capability is supported.

**6. Does a `true` manifest guarantee `isNativeMethodPrefixSupported() == true`?** No; the JVM may still not support the optional capability.

**7. Does a `null` prefix mean the JVM picks the best name automatically?** No, `null` or an empty string **disables retry** for that transformer.

**8. Between normal JNI resolution and prefix fallback, which runs first?** Normal resolution runs first; fallback runs only after it fails.

**9. Does `RegisterNatives` differ from automatic JNI linking?** Yes, yet Javadoc documents prefix-aware retry for both mechanisms.

**10. Is `wrapped_` a good prefix choice?** Not ideal, as it collides easily. Use an agent-specific prefix.

**11. Does enabling native prefix automatically enable `Can-Retransform-Classes`?** No. The two capabilities are independent.

**12. Can you add a native wrapper to an already-loaded class?** Not safely assumed; redefinition/retransformation restricts structural changes. Prefer load-time wrapping.

**13. Can this fix a missing `.dll`?** No. Fix the native library, paths, symbols, or ABI directly.

**14. Can you instrument every JDK native method?** No guarantee; depends on class modifiability, timing, JVM internals, and policy.

**15. Does `return null` in `transform` instrument a method?** No, it leaves the classfile unchanged.

**16. Why did the demo program still run when the manifest was `false`?** It caught and asserted the UOE and continued; no native code needed a prefix to run.

**17. Should you use JFR/JMX instead of native prefix?** Many observability goals fit JFR/JMX/APM better; native prefix is a specialized tool for JNI wrappers.

**18. Can this prefix be used for the FFM API?** Not automatically; FFM interop differs from JNI native method resolution.

**19. Why do agents need security reviews?** An agent can rewrite class bytecode and affect the entire process's behavior, not merely read metrics.

**20. What did the runnable example actually verify?** Java agent startup, `true`/`false` manifest capability, exceptions, setting/clearing the prefix, and `removeTransformer`; it **did not** verify end-to-end JNI binding.

## 15. Pre-production checklist

- [ ] Confirm the problem genuinely requires wrapping a **native method**, not merely instrumenting Java methods.
- [ ] Read `setNativeMethodPrefix` Javadoc and understand native resolution fallback rather than binary JNI patching.
- [ ] Use `ClassFileTransformer` to emit a Java wrapper and matching renamed native method signature.
- [ ] Assign each transformer a distinctive prefix and test against collisions.
- [ ] Register the transformer before setting the prefix, using the exact same instance.
- [ ] Set `Can-Set-Native-Method-Prefix: true` in the main manifest when needed.
- [ ] Check `isNativeMethodPrefixSupported` and degrade when `false`.
- [ ] Never confuse `Can-Retransform-Classes`/`Can-Redefine-Classes` with native prefix capability.
- [ ] For structural rewrites, register early in `premain` before initial target class definition.
- [ ] Test both automatic JNI symbol lookup and `RegisterNatives` when supported by your tool.
- [ ] Never mistake the no-op capability demo for proof of JNI fallback.
- [ ] Never use prefixing to "patch over" native library deployment errors.
- [ ] Control agent ordering and multi-layer wrappers.
- [ ] Preserve arguments, returns, exceptions, and ABI, ensuring instrumentation code is non-recursive.
- [ ] Never indiscriminately instrument core JDK classes or sensitive methods.
- [ ] Enforce agent JAR security, class allowlists, overhead monitoring, and rollback.
- [ ] Run tests on the exact target JVM vendor/OS/JNI library and Java 17/21/25 runtime.

## 16. Official sources

- [Java SE 17 — Instrumentation](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): `setNativeMethodPrefix`, `isNativeMethodPrefixSupported`, exceptions, JNI fallback, multi-transformer layers.
- [Java SE 25 — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): current API contract on newer JDKs.
- [Java SE 17 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): `transform`, `return null`, class-load ordering, and transformer definition.
- [Java SE 25 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): multi-agent transformer order and class circularity errors.
- [Java SE 17 — java.lang.instrument package specification](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/package-summary.html): `Premain-Class`, `Agent-Class`, manifest capabilities.
- [Java SE 25 — java.lang.instrument package specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html): Java agent lifecycle and dynamic loading controls.
- [Java Native Interface Specification, JDK 17](https://docs.oracle.com/en/java/javase/17/docs/specs/jni/index.html): native method resolution, mangling, and `RegisterNatives`.
- [JVM TI Specification, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html): redefine/retransform restrictions, native tooling behavior.
