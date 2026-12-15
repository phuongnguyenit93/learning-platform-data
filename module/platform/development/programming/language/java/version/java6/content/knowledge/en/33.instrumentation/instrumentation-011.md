# Testing Transformations, Undoing Transformations, and Reading Class Files

## 1. Goal: verifying transformed bytecode, knowing how to revert, and reading the right class file source

A Java agent can register a `ClassFileTransformer` to observe or modify class files when they are loaded or when the JVM performs `retransformClasses`/`redefineClasses`. In a real system, the question is not merely "was the transformer called?", but three distinct questions:

1. **Did the transformation take real effect?** Does code executing in the JVM behave as expected, and is the returned class file valid?
2. **What does removing a transformation mean?** Does `removeTransformer` merely unregister the *callback*, or does it also revert already-transformed methods?
3. **Where are class files read from?** Can bytecode on the classpath/JAR, bytes inside `classfileBuffer`, and the live definition inside the JVM differ from one another?

`java.lang.instrument.Instrumentation`, `ClassFileTransformer`, and `retransformClasses` are Java Instrumentation APIs **still current in Java SE 26**; retransformation and registering transformers with `canRetransform` date back to Java 6. In modern JDKs, `java.lang.classfile.ClassFile` is the **standard Class-File API since Java 24** for reading, writing, and transforming class-file models. Hence this lesson separates two practice levels:

- **Java 17+:** startup `-javaagent`, transformer, removing transformer, retransform/redefine, and reading bytes via resource streams; compiled/run on JDK 17 or higher.
- **Java 24+:** reading `SampleTarget.class` with `java.lang.classfile.ClassFile.of().parse(bytes)` and inspecting the class model; **do not compile this part with `--release 17`**.

**Biggest warning:** `Instrumentation.removeTransformer(transformer)` **does not automatically revert already-applied transformations** on loaded classes. It only removes the registration for future definitions (and concurrently running callbacks may still arrive late). Restoring a loaded definition requires an explicit strategy: pipeline retransformation can restore under controlled conditions, or redefinition with verified saved original bytecode, followed by behavioral verification.

**This lesson includes three Java 17+ programs and one Java 24+ program compiled, executed, and verified against OpenJDK 24 stdout.** Replacing an equal-length string in bytes is solely a **non-schema-changing test fixture**, not how production bytecode transformers should be written.

### After this lesson, you will know how to

1. Diagram the `ClassLoader` → transformer → verifier → installed class definition flow.
2. Use `premain` and manifests with `Premain-Class`, `Can-Retransform-Classes`, and `Can-Redefine-Classes`.
3. Distinguish `addTransformer(transformer)` from `addTransformer(transformer, true)`.
4. Understand the consequences when `transform` returns `null`, returns a modified byte copy, or throws an exception.
5. Verify **class identity**, callback counts, method behavior, and original classfile bytes.
6. Know that `removeTransformer` **does not** roll back already-transformed classes.
7. Know that `retransformClasses` restores definitions according to transformer-reapplication rules, which does not automatically guarantee returning to the initial artifact if other transformation layers remain.
8. Know that `redefineClasses` with `ClassDefinition` can install explicit classfile bytes, yet remains subject to JVM limits and any still-registered transformers.
9. Understand that bytes from `Class.getResourceAsStream` may reflect the original artifact rather than running bytecode, or may not exist with custom class loaders.
10. Use `java.lang.classfile.ClassFile` (from Java 24) to parse and verify class name, major version, and methods.
11. Use `javap -v`, `-c`, `-p` to inspect compiled class files without running an agent.
12. Design regression tests, negative tests, and controlled rollout/rollback without touching out-of-scope classes.

~~~text
             SampleTarget.java
                    |
                 javac
                    |
          SampleTarget.class (artifact)
                    |
               ClassLoader
                    |
          classfileBuffer (bytes)
                    |
             Transformer #1
                    |
            copies and patches
                    |
             Transformer #2...
                    |
              JVM verifier
                    |
       Installed definition in JVM
                    |
             SampleTarget.value()
                    |
               MODIFIED_VALUE

         removeTransformer(#1)
                    |
      Registration removed only
                    |
     Existing method still patched

       retransformClasses(Target)
                    |
       Initial bytes + remaining
           transformer semantics
                    |
       Original possible ONLY
       under controlled pipeline
~~~

## 2. Distinguishing three places holding "class bytes"

### 2.1. Artifact: class file on disk or inside a JAR

After running `javac`, a class file follows the JVM Specification binary format, starting with **magic bytes `CA FE BA BE`**, containing version, constant pool, fields, methods, and attributes. For example, compiling with Java 17 target produces **major version 61**.

~~~bash
javac -encoding UTF-8 --release 17 SampleTarget.java
javap -v -p SampleTarget
javap -c -p SampleTarget
~~~

These commands are **illustrative**, run in the directory holding `SampleTarget.java`. `javap -v` displays the constant pool, classfile major/minor version, and attributes; `javap -c` prints bytecode instructions. This is the **artifact file**, not the definition installed in the JVM after agents rewrite code.

### 2.2. `classfileBuffer`: bytes inside a `ClassFileTransformer` callback

~~~java
byte[] transform(
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer);
~~~

This is a **callback signature snippet**; requires importing `java.security.ProtectionDomain`. `classfileBuffer` is the **input to the current transformer**, not guaranteed to be either the original artifact or the final installed runtime bytes.

- On initial class load, the first transformer normally receives the bytes supplied by the classloader to `defineClass`.
- Across multiple transformers, the output of an earlier transformer becomes the input to the next.
- During redefinition, the transformer may receive bytes from the supplied `ClassDefinition`.
- During retransformation, the JVM uses initial bytes per contract and reapplies transformers, with nuances around constant pool/ordering/attributes and non-retransform-capable transforms.

**Never mutate `classfileBuffer` in place**; when making changes, allocate/copy a new `byte[]` and return the new array. If making no changes, return `null`.

### 2.3. Installed definition: the class the JVM is executing

The JVM verifies and installs the class definition after transformations succeed. **`Class<?>` has no public `getClassFileBytes()` method to dump the bytes currently executing**. `Instrumentation.getAllLoadedClasses()` returns **`Class<?>[]`**, not runtime bytes; Java Reflection describes members and structure rather than exporting a complete classfile copy.

When the app calls `SampleTarget.value()` and receives `"MODIFIED_VALUE"`, that is **behavioral evidence** that the active method definition was transformed. Reading `SampleTarget.class` from resources can still show `"ORIGINAL_VALUE"` — those two observations do not contradict each other.

### 2.4. Three sources can differ

| Source | How obtained | Primary meaning | Does not guarantee |
| --- | --- | --- | --- |
| Artifact in classes/JAR | `Files.readAllBytes(path)` or `Class.getResourceAsStream(...)` | Bytes stored in classpath/resource source | Exact installed runtime bytes |
| `classfileBuffer` | `ClassFileTransformer.transform` callback | Input bytes entering that transformer layer | Original disk bytes if preceded by another transformer |
| Active JVM class definition | Behavior checks / Reflection / JFR, or capturing bytes via instrumentation callbacks per policy | Runtime behavior and metadata | A public `Class#getClassFileBytes()` |
| Replacement definition | `ClassDefinition(c, replacementBytes)` | Bytes application requests to redefine | Support for all schema changes |
| Class-File API model | `ClassFile.of().parse(bytes)` Java 24+ | Parses an existing binary classfile into a model | Automatically reading the "current loaded class" without input bytes |

**Bottom line:** When debugging classfiles, specify whether you are "reading from an artifact", "reading callback bytes", or "verifying runtime behavior"; never use those three phrases interchangeably.

## 3. API contracts: `addTransformer`, `removeTransformer`, `retransformClasses`, `redefineClasses`

### 3.1. Registering a transformer

~~~java
Instrumentation inst = /* provided by JVM in premain */;
inst.addTransformer(transformer, true);
~~~

**Snippet**, assuming `inst`/`transformer` variables exist. The second line requests a **retransformation-capable transformer**. The JVM must return `inst.isRetransformClassesSupported() == true`; otherwise `addTransformer(transformer, true)` throws `UnsupportedOperationException`.

Conversely:

~~~java
inst.addTransformer(transformer);
~~~

Snippet. The one-parameter overload is equivalent to `addTransformer(transformer, false)`. The transformer can still observe **future class loads** and **redefinitions**, yet its callback **does not re-run** for retransformations of already-loaded classes. The JVM can **reapply prior output** of a non-capable transformer without re-invoking its callback — a crucial detail when planning rollback.

### 3.2. What does `removeTransformer` return?

~~~java
boolean removed = inst.removeTransformer(transformer);
~~~

**`true`** means the transformer instance was present in the registry and the matching registration was just removed. **`false`** means no active matching registration was found; it never means "the class was reverted".

Per Java SE 26 Javadoc, even after `removeTransformer`, callbacks from **concurrently executing class loading** can still arrive. Transformers must tolerate late calls and avoid closing resources prematurely while callbacks may still run.

Never register the same transformer instance multiple times: if you do, `removeTransformer` removes only the **most recent matching registration**, risking leaks and confusing ownership.

### 3.3. What definition does retransformation start from?

`inst.retransformClasses(Target.class)` re-runs the pipeline by these rules:

1. Starts from the **initial classfile bytes** of the class definition (or bytes from the most recent redefinition), which may not match the initial artifact **bit-for-bit** because the JVM may adjust the constant pool, ordering, or attributes.
2. For **retransformation-incapable** transformers still registered, their prior outputs are **reused** without necessarily invoking callbacks.
3. For **retransformation-capable** transformers still registered, the JVM invokes callbacks to produce new output.
4. The JVM verifies and installs the new definition if it complies with JVM TI restrictions.

~~~java
if (inst.isRetransformClassesSupported()
        && inst.isModifiableClass(Target.class)) {
    inst.retransformClasses(Target.class);
}
~~~

**Snippet**. Retransform can fail if the class is unmodifiable or bytecode is invalid. **Never assume that retransforming with no callback means every agent's edits vanished.** If a non-retransform-capable transformer altered the class, its output can be retained per contract.

### 3.4. Redefinition: supplying concrete bytes

~~~java
inst.redefineClasses(
    new ClassDefinition(Target.class, originalClassfileBytes));
~~~

**Snippet**, where `originalClassfileBytes` has been verified by the application. `redefineClasses` installs a definition from the supplied bytes and remains subject to redefinition-participating transformers still registered. For reliable "undo", you need verified original bytes matching target/classloader/class version, control over active transformers, and **post-redefine behavioral checks**.

### 3.5. Removing a transformer differs from reverting a class

| Operation | Alters transformer registry? | Can alter loaded definition? | Meaning |
| --- | --- | --- | --- |
| `addTransformer(t, true)` | Yes, adds | Not directly on old classes | Prepares callback for future events/retransforms |
| `removeTransformer(t)` | Yes, removes | **Does not auto-alter** | Stops registering for new callbacks |
| `retransformClasses(c)` | No | Yes | Re-runs pipeline per JVM rules |
| `redefineClasses(def)` | No | Yes | Supplies different definition bytes |
| `Class.getResourceAsStream("X.class")` | No | No | Reads resource if classloader exposes it |
| `ClassFile.of().parse(bytes)` | No | No | Inspects existing bytes |

### 3.6. Arbitrary class schemas cannot be freely reverted

JVM TI restricts retransform/redefine edits such as superclass changes, field/method layouts/signatures, and certain class attributes. `isModifiableClass(c) == true` **does not mean** "every bytecode/schema edit is valid". The demo alters only an **equal-length string literal** in the constant pool, without adding/removing methods or fields or altering hierarchy.

## 4. `ClassFileTransformer`: callbacks, ordering, errors, and byte safety

### 4.1. Two `transform` forms

`ClassFileTransformer` has a five-parameter overload and a `Module`-aware overload (since Java 9). In Java 17, both have `default` implementations; **do not treat this interface as a functional interface for arbitrary lambdas**.

~~~java
ClassFileTransformer transformer = new ClassFileTransformer() {
    @Override
    public byte[] transform(ClassLoader loader,
            String internalName,
            Class<?> beingRedefined,
            ProtectionDomain domain,
            byte[] input) {
        if (!"com/example/Target".equals(internalName)) {
            return null;
        }
        return input.clone(); // Valid copy, yet no modifications made.
    }
};
~~~

**Snippet**; requires importing `java.lang.instrument.ClassFileTransformer` and `java.security.ProtectionDomain`. `internalName` uses `/` instead of `.` for package paths. A callback should never modify bytes of a class outside its allowlist.

### 4.2. Callback exceptions do not automatically abort class loading

Per Javadoc, if a transformer throws an uncaught exception, the JVM still calls remaining transformers; in terms of transformation effect, it is handled like **returning `null`**. Therefore **never use `throw` in a transformer as a transaction rollback**. For malformed input, `IllegalClassFormatException` aids diagnostics/logging yet does not replace a fail-closed policy at the agent/application level.

In tests:
- Confirm callbacks actually ran via a bounded counter.
- Compare input/output hashes or bytes on the exact target.
- Separate "callback ran" from "definition installed" and "business behavior is right".
- Use fixture classes free of risky side effects.

### 4.3. Transformer order matters

With multiple transformers, the output of one is input to the next. Javadoc defines priority groups:
1. **Retransformation-incapable** Java transformers;
2. Retransformation-incapable native;
3. **Retransformation-capable** Java transformers;
4. Retransformation-capable native.

Within each group, transformers run in registration order. When planning undo, account for **which layers remain active** and which non-capable layers the JVM reapplies automatically. Never inspect only your own transformer and assume the rest of the pipeline is empty.

### 4.4. Do not mutate the input buffer

~~~java
byte[] result = input.clone();
System.arraycopy(replacement, 0, result, offset, replacement.length);
return result;
~~~

**Snippet**. Cloning the input ensures downstream transformers never see input mutated unexpectedly outside contract. For production bytecode edits, use a parser/rewriter that understands the constant pool, stack maps, and classfile version rather than widespread "string find-and-replace".

### 4.5. Late callbacks can still arrive after removing a transformer

Even after `removeTransformer(t)` returns `true`, another thread may already have entered the class definition/transform pipeline and invoke `t` afterward. When `t` uses logs, metrics, or network resources, its lifecycle must stay safe for running callbacks:
- mark state as stopping;
- do not tear down data still used by active callbacks;
- limit synchronization to avoid lock recursion during class loading;
- wait or use ref-counting/coordination if needed;
- do not assume Java APIs provide a "join all transformer callbacks" call.

## 5. How can class files be read?

### 5.1. Reading classfile resources in Java 17+

~~~java
try (InputStream stream =
        Example.class.getResourceAsStream("/SampleTarget.class")) {
    if (stream == null) {
        throw new IllegalStateException("Resource unavailable");
    }
    byte[] bytes = stream.readAllBytes();
    // Resource bytes; DO NOT assume these are the installed definition.
}
~~~

**Snippet**, requiring `java.io.InputStream`. `/SampleTarget.class` is an absolute resource path on the context class's classpath. For a class in package `com.example`, the resource path would be `/com/example/SampleTarget.class`. Relative names without a leading `/` resolve relative to the calling class's package.

**Never assume a resource always exists:**
- A custom class loader may define a class from bytes without exposing `.class` resources;
- Dynamically generated/hidden classes may lack a resource URL;
- An artifact may have been modified or deleted after class loading;
- JPMS/module encapsulation or custom loaders can affect resource lookup;
- A multi-release JAR can select a version-specific class entry;
- Container/classpath overlays may hold multiple resources;
- Runtime transformations never write back to the `.class` file.

### 5.2. Reading files via `Path` and `Files`

~~~java
Path classFile = Path.of("classes", "SampleTarget.class");
byte[] bytes = Files.readAllBytes(classFile);
~~~

**Snippet**, requiring `java.nio.file.Path` and `java.nio.file.Files`. This path exists only under your known build layout. For JARs, use `JarFile`/`ZipFile` entries or `JarURLConnection`/resource streams; never append `/SampleTarget.class` to a JAR filename as if it were an ordinary directory.

### 5.3. Reading binary headers accurately

~~~text
CA FE BA BE   00 00   00 3D   ...
| magic     | minor | major=61 (Java 17 class file)
~~~

Illustrative layout. The major version of a classfile compiled with `--release 17` is `61`. Other Java versions yield other major versions. **Valid magic alone does not prove a valid classfile**; you must also parse the constant pool, method/field tables, attributes, and bytecode verifier constraints.

### 5.4. `javap` does not inspect the running definition

~~~bash
javap -v -p classes/SampleTarget.class
javap -c -p SampleTarget
~~~

Illustrative commands. Depending on `javap` options/paths, it reads the **artifact** from disk or classpath; it does not connect to a running JVM and dump "installed post-agent bytes". Thus `javap` can show `ORIGINAL_VALUE` while the app returns `MODIFIED_VALUE`. Both observations can be true simultaneously.

### 5.5. No official API dumps installed class bytes from `Class`

`Class<?>` exposes `getDeclaredMethods`, `getDeclaredFields`, `getClassLoader`, and `getModule`, yet exposes no `getClassFileBytes`. `Instrumentation.getAllLoadedClasses()` returns `Class` objects, not bytes. To inspect classfile bytes during load/retransform, use a transformer with **narrow scope and trusted provenance**, or supported JVM diagnostics; never use reflection hacks or unsupported internal APIs to extract bytecode.

## 6. Java 24+ Class-File API: reading class files with the official parser

`java.lang.classfile.ClassFile` and `ClassModel` form the **standard Class-File API since Java 24 (JEP 484)**. They remain available in Java SE 26 as the modern way to parse, generate, and transform classfiles on JDK 24+. A real parser understands the constant pool, method models, and attributes instead of editing raw byte strings haphazardly.

### 6.1. Simple parsing example

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;

ClassModel model = ClassFile.of().parse(bytes);
String internalName = model.thisClass().asInternalName();
int version = model.majorVersion();
boolean found = model.methods().stream().anyMatch(
        method -> "value".equals(method.methodName().stringValue()));
~~~

**Snippet**, where `bytes` is an array read by the application, not current installed JVM bytes. `ClassModel` uses **lazy parsing** across many components: accessing nested attributes after `parse` can still throw `IllegalArgumentException` if the classfile is malformed; never assume `parse` completed deep validation if you only read the header.

### 6.2. Can Java 17/21 use `java.lang.classfile`?

**No.** This official API starts in Java 24. The example below must compile with `--release 24` or newer. If a library must support Java 17/21, you can:
- Use `javap` to analyze artifacts manually;
- Use a maintained classfile library like **ASM** supporting the target classfile version, if dependencies permit;
- Use simple header/metadata parsing when sufficient, without writing complex bytecode transformers by hand.

Never import `java.lang.classfile` in `--release 17` source and add arbitrary JVM flags; the API simply does not exist in Java 17.

### 6.3. The Class-File API does not restore classes by itself

Even when the parser reads a file cleanly, installing bytes into the JVM still requires `Instrumentation`/JVM capabilities and class eligibility. `ClassFile.parse` **analyzes bytes** — it is neither `retransformClasses` nor rollback; the parser offers no magic to strip installed modifications from the JVM.

## 7. Testing mindset: three layers of evidence together

A solid instrumentation test separates:

**Layer 1 — Configuration and callbacks:**
- Agent `premain` ran;
- Manifest capabilities granted by JVM;
- `isModifiableClass(target) == true`;
- Your transformer observed the right class name/classloader;
- Callback counts match expectations without touching unrelated classes.

**Layer 2 — Bytes/classfile:**
- Original artifact has valid magic/version/class name;
- Transformer received expected input bytes;
- Output bytes do not corrupt the classfile;
- Original reference comes from a trusted source (artifact hash/version/classloader);
- Parser/verifier reports no malformation;
- Binary name/schema unchanged unless permitted by the JVM.

**Layer 3 — Runtime behavior and undo:**
- Invoking the method after class load returns the transformed value;
- After `removeTransformer`, the method keeps its modified definition;
- Deliberately calling `retransformClasses` in a controlled pipeline with no remaining transformers restores baseline;
- Calling `redefineClasses` with patched bytes alters behavior;
- Calling `redefineClasses` with original source bytes restores behavior;
- Re-reading the resource artifact still shows it unchanged;
- Cleanup is controlled, affecting no out-of-scope classes.

**Asserting `callback-count > 0` alone is never enough.** A transformer might return `null`, the verifier might reject output, transformation might hit a different classloader, or active calls might execute old frames.

## 8. Runnable Java 17+: startup agent testing transform and undo

The lab uses three Java files:
- `LabAgent.java`: agent receiving `Instrumentation` in `premain`, registering a **retransformation-capable** transformer targeting only `SampleTarget`.
- `SampleTarget.java`: method returning string literal `ORIGINAL_VALUE`.
- `TransformationLifecycleDemo.java`: asserts each stage, reads the original resource, removes the transformer, retransforms, redefines, and checks output.

The agent JAR is built with manifest:
- `Premain-Class: LabAgent`;
- `Can-Retransform-Classes: true`;
- `Can-Redefine-Classes: true`.

All test code targets Java 17 and uses only standard Java libraries.

### 8.1. `SampleTarget.java`

~~~java
public final class SampleTarget {
    public static String value() {
        return "ORIGINAL_VALUE";
    }
}
~~~

`SampleTarget` intentionally keeps its method minimal, with no static side effects and no DB or network dependencies. We **only** replace the string literal in the compiler-emitted classfile. The replacement `MODIFIED_VALUE` has the exact same ASCII byte length as `ORIGINAL_VALUE`, so the fixture can swap bytes without changing the constant-pool entry's size.

**Note:** This byte-string replacement **is safe only in this controlled test class**, where we assert a single occurrence, equal byte length, known compiler output, and tested runtime. Never put this into a production bytecode rewriter, because arbitrary strings can sit across multiple constant-pool entries, modified UTF-8, attributes, debug metadata, or other structures.

### 8.2. `LabAgent.java`

~~~java
import java.lang.instrument.*;
import java.nio.charset.StandardCharsets;
import java.security.ProtectionDomain;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicInteger;

public final class LabAgent {
    private static volatile Instrumentation instrumentation;
    static volatile byte[] inputAtLoad;
    static final AtomicInteger transformations = new AtomicInteger();
    private static volatile ClassFileTransformer transformer;
    private static final String ORIGINAL = "ORIGINAL_VALUE";
    private static final String REPLACEMENT = "MODIFIED_VALUE";

    public static void premain(String arguments, Instrumentation inst) {
        instrumentation = inst;
        if (!inst.isRetransformClassesSupported() || !inst.isRedefineClassesSupported()) {
            throw new IllegalStateException("Required capabilities absent");
        }
        transformer = new ClassFileTransformer() {
            @Override public byte[] transform(ClassLoader loader, String className,
                    Class<?> classBeingRedefined, ProtectionDomain protectionDomain,
                    byte[] classfileBuffer) {
                if (!"SampleTarget".equals(className)) return null;
                inputAtLoad = classfileBuffer.clone();
                transformations.incrementAndGet();
                return replaceLiteral(classfileBuffer, ORIGINAL, REPLACEMENT);
            }
        };
        inst.addTransformer(transformer, true);
        System.out.println("agent-started=true");
    }

    static Instrumentation instrument() {
        if (instrumentation == null) throw new IllegalStateException("-javaagent missing");
        return instrumentation;
    }

    static boolean detach() {
        ClassFileTransformer saved = transformer;
        boolean removed = instrument().removeTransformer(saved);
        transformer = null;
        return removed;
    }

    static byte[] replaceLiteral(byte[] src, String from, String to) {
        byte[] needle = from.getBytes(StandardCharsets.US_ASCII);
        byte[] replacement = to.getBytes(StandardCharsets.US_ASCII);
        if (needle.length != replacement.length) {
            throw new IllegalArgumentException("Only equal length literals in test");
        }
        byte[] result = src.clone();
        int matches = 0;
        for (int i = 0; i <= result.length - needle.length; i++) {
            boolean match = true;
            for (int j = 0; j < needle.length; j++) {
                if (result[i + j] != needle[j]) { match = false; break; }
            }
            if (match) {
                System.arraycopy(replacement, 0, result, i, replacement.length);
                matches++;
                i += needle.length - 1;
            }
        }
        if (matches != 1) throw new IllegalArgumentException("Expected one literal, got " + matches);
        return result;
    }
}
~~~

**Code walkthrough:** `LabAgent.premain` runs before application `main`, checks JVM capabilities, and registers the transformer. Only `SampleTarget` is patched; all other classes return `null`. `inputAtLoad` stores a clone of the callback bytes to compare against the original resource in the test. `AtomicInteger` counts callbacks. `replaceLiteral` enforces equal ASCII length, clones the array, and requires exactly one occurrence — failing fast rather than silently touching other bytes.

**Remember:** This transformer uses no bytecode API; it is a fixture illustrating lifecycle rather than a general String-constant replacement pattern. In production, use a maintained parser/transformer library matching your target JDK/version.

### 8.3. `TransformationLifecycleDemo.java`

~~~java
import java.io.InputStream;
import java.lang.instrument.*;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class TransformationLifecycleDemo {
    static void check(boolean okay, String name) {
        if (!okay) throw new AssertionError(name);
    }

    static byte[] readResource(String name) throws Exception {
        try (InputStream stream = TransformationLifecycleDemo.class.getResourceAsStream(name)) {
            if (stream == null) throw new IllegalStateException("Missing " + name);
            return stream.readAllBytes();
        }
    }

    static boolean containsOriginal(byte[] bytes) {
        return new String(bytes, StandardCharsets.ISO_8859_1)
                .contains("ORIGINAL_VALUE");
    }

    public static void main(String[] args) throws Exception {
        Instrumentation inst = LabAgent.instrument();
        check(inst.isRetransformClassesSupported() && inst.isRedefineClassesSupported(),
                "manifest support missing");
        check(inst.isModifiableClass(SampleTarget.class), "target not modifiable");

        String loaded = SampleTarget.value();
        check("MODIFIED_VALUE".equals(loaded), "load transform not applied");
        check(LabAgent.transformations.get() == 1, "expected one target transform");

        byte[] resourceBytes = readResource("/SampleTarget.class");
        check((resourceBytes[0] & 255) == 0xCA
                && (resourceBytes[1] & 255) == 0xFE
                && (resourceBytes[2] & 255) == 0xBA
                && (resourceBytes[3] & 255) == 0xBE, "CAFEBABE missing");
        check(containsOriginal(resourceBytes), "original resource missing");
        check(Arrays.equals(resourceBytes, LabAgent.inputAtLoad),
                "load callback should see original classfile bytes");

        boolean detached = LabAgent.detach();
        check(detached, "transformer was not registered");
        check("MODIFIED_VALUE".equals(SampleTarget.value()),
                "removing transformer should not restore class");
        inst.retransformClasses(SampleTarget.class);
        check("ORIGINAL_VALUE".equals(SampleTarget.value()),
                "retransformation without transformer should restore baseline");
        byte[] patched = LabAgent.replaceLiteral(
                resourceBytes, "ORIGINAL_VALUE", "MODIFIED_VALUE");
        inst.redefineClasses(new ClassDefinition(SampleTarget.class, patched));
        check("MODIFIED_VALUE".equals(SampleTarget.value()),
                "redefinition using patched bytes");
        inst.redefineClasses(new ClassDefinition(SampleTarget.class, resourceBytes));
        check("ORIGINAL_VALUE".equals(SampleTarget.value()),
                "redefinition using original bytes");
        check(Arrays.equals(resourceBytes, readResource("/SampleTarget.class")),
                "classpath resource changed unexpectedly");

        System.out.println("retransform-supported=true");
        System.out.println("redefine-supported=true");
        System.out.println("target-modifiable=true");
        System.out.println("original-resource-magic=CAFEBABE");
        System.out.println("load-transform-count=" + LabAgent.transformations.get());
        System.out.println("initial-result=" + loaded);
        System.out.println("captured-input-equals-resource=true");
        System.out.println("resource-still-original-after-transform=true");
        System.out.println("removed-transformer=" + detached);
        System.out.println("value-after-remove=MODIFIED_VALUE");
        System.out.println("value-after-retransform=ORIGINAL_VALUE");
        System.out.println("value-after-redefine-patched=MODIFIED_VALUE");
        System.out.println("value-after-redefine-original=ORIGINAL_VALUE");
        System.out.println("resource-still-original=true");
        System.out.println("tests=PASS");
    }
}
~~~

**Code walkthrough:** `LabAgent.instrument()` returns `Instrumentation` only when the agent started properly. `SampleTarget.class` is loaded and transformed on first use by the app. `readResource` reads the compiled class file from classpath, not the installed definition. After `detach()`, the method still returns the transformed result. `retransformClasses` here runs after the sole transformer was removed, reverting to baseline. Two `redefineClasses` calls pass patched and original bytes sequentially, with assertions confirming bidirectional behavior.

### 8.4. Manifest `agent.mf`

~~~text
Manifest-Version: 1.0
Premain-Class: LabAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true
~~~

**Leave a trailing blank line** when saving the manifest. Without `Can-Retransform-Classes: true`, `addTransformer(transformer, true)`/`retransformClasses` can be rejected; without `Can-Redefine-Classes: true`, redefine can be rejected. The JVM must also actually support those capabilities. Never assume the manifest alone guarantees an operation will succeed.

### 8.5. Compile, package JAR, and run on Java 17+

Place all 3 source files and the manifest in the same folder. Bash/Linux/macOS commands:

~~~bash
mkdir -p classes
javac -encoding UTF-8 --release 17 -d classes LabAgent.java SampleTarget.java TransformationLifecycleDemo.java
jar --create --file lab-agent.jar --manifest agent.mf -C classes LabAgent.class -C classes 'LabAgent$1.class'
java -javaagent:lab-agent.jar -cp classes TransformationLifecycleDemo
~~~

Note **`LabAgent$1.class`**, because the anonymous `ClassFileTransformer` in `LabAgent.java` compiles into a separate inner class file. Packaging only `LabAgent.class` without the inner class triggers `NoClassDefFoundError` when `premain` instantiates the transformer. Single quotes in bash protect `$1` from shell expansion.

In PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path classes | Out-Null
javac -encoding UTF-8 --release 17 -d classes LabAgent.java SampleTarget.java TransformationLifecycleDemo.java
jar --create --file lab-agent.jar --manifest agent.mf -C classes LabAgent.class -C classes 'LabAgent$1.class'
java "-javaagent:lab-agent.jar" -cp classes TransformationLifecycleDemo
~~~

**Tested environment:** OpenJDK 24 used to compile with `--release 17`, package the JAR, and run. No attach API, no remote instrumentation enabled, no real application code modified.

### 8.6. Verified exact stdout

~~~text
agent-started=true
retransform-supported=true
redefine-supported=true
target-modifiable=true
original-resource-magic=CAFEBABE
load-transform-count=1
initial-result=MODIFIED_VALUE
captured-input-equals-resource=true
resource-still-original-after-transform=true
removed-transformer=true
value-after-remove=MODIFIED_VALUE
value-after-retransform=ORIGINAL_VALUE
value-after-redefine-patched=MODIFIED_VALUE
value-after-redefine-original=ORIGINAL_VALUE
resource-still-original=true
tests=PASS
~~~

### 8.7. Stage-by-stage breakdown

**Agent loaded:** `agent-started=true` means `premain` ran and registered the transformer before application `main`. When absent, check startup flags and manifest.

**Capabilities:** `retransform-supported=true`, `redefine-supported=true`, and `target-modifiable=true` verify both agent-level operation support and class-level eligibility on the test JVM.

**Input artifact:** `original-resource-magic=CAFEBABE` shows the resource starts with the classfile magic bytes. `captured-input-equals-resource=true` holds in this fixture with simple classpath loading and a single first transformer. With custom loaders or multiple transformers, never assume they always match byte-for-byte.

**Load-time transformation:** `load-transform-count=1` and `initial-result=MODIFIED_VALUE` verify the callback actually altered the class loaded by the JVM. This behavioral check is far stronger than counting callbacks alone.

**Removal:** `removed-transformer=true` alongside `value-after-remove=MODIFIED_VALUE` proves unregistering the callback **does not revert the active definition**.

**Retransform:** `value-after-retransform=ORIGINAL_VALUE` proves the test restored baseline **within a simple pipeline with no remaining transformers**. That outcome does not automatically generalize to multi-agent setups or non-retransform-capable transforms.

**Redefine:** `value-after-redefine-patched=MODIFIED_VALUE` and `value-after-redefine-original=ORIGINAL_VALUE` prove specific classfile bytes can be installed sequentially when capable and schema-compatible.

**Resource bytes:** `resource-still-original=true` proves the classpath artifact is never updated when the JVM replaces definitions in memory. This refutes the misconception that "reading `.class` shows current runtime bytecode".

## 9. Runnable Java 24+: inspecting a classfile via the Class-File API

This standalone program uses package `java.lang.classfile`. It reads **`classes/SampleTarget.class`** compiled with `javac --release 17`, parses it into a `ClassModel`, and verifies:
- Internal class name is `SampleTarget`;
- Major version is `61` (Java 17);
- Method `value` exists;
- The artifact file contains literal `ORIGINAL_VALUE`;
- Input with wrong magic/truncated bytes is rejected with `IllegalArgumentException`.

The program requires no Java agent, modifies no files, and does not use `Instrumentation`. It verifies **readability and structure of the original artifact**, rather than runtime behavior of a transformed class.

### 9.1. `ClassFileInspectionDemo.java`

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class ClassFileInspectionDemo {
    static void check(boolean okay, String reason) {
        if (!okay) throw new AssertionError(reason);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("classfile path required");
        byte[] bytes = Files.readAllBytes(Path.of(args[0]));
        ClassModel model = ClassFile.of().parse(bytes);
        String className = model.thisClass().asInternalName();
        boolean methodExists = model.methods().stream().anyMatch(
                method -> "value".equals(method.methodName().stringValue()));
        boolean hasOriginal = new String(bytes, StandardCharsets.ISO_8859_1)
                .contains("ORIGINAL_VALUE");
        boolean badRejected = false;
        try {
            ClassFile.of().parse(new byte[]{0, 1, 2});
        } catch (IllegalArgumentException expected) {
            badRejected = true;
        }
        check("SampleTarget".equals(className), "wrong class name");
        check(model.majorVersion() == 61, "should be Java 17 version 61");
        check(methodExists && hasOriginal && badRejected, "classfile inspection failed");
        System.out.println("classfile-name=" + className);
        System.out.println("classfile-major-version=" + model.majorVersion());
        System.out.println("method-value-found=" + methodExists);
        System.out.println("original-literal-present=" + hasOriginal);
        System.out.println("malformed-input-rejected=" + badRejected);
        System.out.println("tests=PASS");
    }
}
~~~

### 9.2. Compile and run with the right target JDK

Keep `SampleTarget.class` built with `--release 17` from Section 8. Run with **JDK 24+**:

~~~bash
javac -encoding UTF-8 --release 24 -d classes ClassFileInspectionDemo.java
java -cp classes ClassFileInspectionDemo classes/SampleTarget.class
~~~

PowerShell is similar:

~~~powershell
javac -encoding UTF-8 --release 24 -d classes ClassFileInspectionDemo.java
java -cp classes ClassFileInspectionDemo "classes/SampleTarget.class"
~~~

Do not compile with Java 17, because `java.lang.classfile` became a standard API in Java 24. If you only have JDK 17, run Section 8 alone and use `javap` or a maintained classfile parser library.

### 9.3. Exact stdout on OpenJDK 24

~~~text
classfile-name=SampleTarget
classfile-major-version=61
method-value-found=true
original-literal-present=true
malformed-input-rejected=true
tests=PASS
~~~

### 9.4. Parsing limitations

`ClassFile.of().parse(bytes)` parses classfiles, yet:
- `ClassModel` can parse lazily; deep malformation errors may only surface when invoking nested accessors;
- The parser does not replace the JVM verifier or linker;
- Searching the literal by decoding raw bytes as `ISO_8859_1` in the demo is purely an ASCII fixture check, not general constant-pool encoding inspection;
- A file on disk may be a different version from a class defined by a custom loader;
- A model parsed from disk does not automatically update when the live JVM runs a different definition.

Production diagnostic tooling should check class version, name, method descriptors, provenance, and SHA-256 of bytes rather than inferring behavior merely because the parser threw no exception.

## 10. When removing a transformation, "restore" is a separate requirement

### 10.1. Why can't `removeTransformer` automatically roll back?

Once the JVM installs a definition, it may already have JIT-compiled it, stored metadata, and entered active stack frames. `removeTransformer` touches only **the hook list** consulted for subsequent class definitions; it does not ask the JVM to replay all transformed definitions. Hence class behavior remains modified when methods are called after removal.

### 10.2. Restoring via `retransform` in a controlled pipeline

If:
- The class loaded from known original bytes;
- Your transformer was registered with `canRetransform=true` and was the sole layer modifying the target;
- You removed that transformer;
- No other non-retransform-capable transformers remain to reapply changes;
- The class was not subsequently redefined with bytes differing from baseline;
- The agent/JVM supports it and the target is modifiable;
- Baseline bytecode remains valid;

then `retransformClasses(Target.class)` can restore original behavior. The demo verifies this exact case.

However, when **other transformers** remain active or non-retransform-capable outputs are reapplied by the JVM, retransform may **fail to revert** to the original artifact. Never expose an `"undo"` API ignoring these dependencies.

### 10.3. Restoring via `redefine` with verified original bytes

An alternative is `redefineClasses(new ClassDefinition(Target.class, originalBytes))` after managing transformer registrations. You must hold original bytes matching the exact **class loader/version**. Never blindly assume original bytes come from a same-named file on the classpath when multi-release JARs, shaded classes, generated classes, or distinct runtime definitions exist.

### 10.4. Active stack frames and state

Per Javadoc, active stack frames of retransformed/redefined methods can continue running **old bytecodes** until they return; new invocations see the updated definition. The JVM does not automatically:
- re-run class initializers;
- reset static fields;
- fix state on existing objects;
- roll back external side effects;
- revert database transactions.

Thus even after `value()` returns to `ORIGINAL_VALUE` in the demo, that **is not a full application rollback**. Production rollback requires canaries, business validation, safe deployment, and restart capability if full consistency cannot be guaranteed.

### 10.5. What should be retained for rollback?

An agent managing multiple classes may need to store **bounded** metadata:
- Class identity: binary name + defining loader identity + module + process;
- Artifact build ID, SHA-256, classfile major version;
- Original definition bytes captured from a trusted source;
- Transformer pipeline/registration versions;
- Counts of classes instrumented, failed, and skipped;
- Operations/capabilities and timestamps;
- Runtime verification checks post-restore.

**Never retain all application classes unboundedly** in heap or dump them to world-readable files; bytes can expose secrets or implementation details. Enforce memory budgets, retention limits, encryption, and access controls.

## 11. Test matrix scenarios for an agent

| Scenario | Expected evidence | How to avoid false positives |
| --- | --- | --- |
| Agent `premain` runs | `agent-started=true` | Do not infer from JAR existence |
| Manifest lacks retransform capability | `isRetransformClassesSupported() == false` or matching startup policy | Never call `addTransformer(t, true)` blindly |
| Target class modifiable | `isModifiableClass(target) == true` | Do not infer from retransform capability |
| Transformer matches target | Internal class name, loader, callback count | Do not transform entire JVM |
| Transformer returns `null` | Original behavior intact | Do not claim patch applied |
| Transformer returns copied bytes | Class verifier accepts; method behavior changed | Never mutate input |
| Other class loads | Unpatched | Allowlist filter |
| Mismatched literal count | Fixture fails rather than silently editing | Require exactly one match |
| Original resource available | Magic/major/name/SHA-256 | Distinguish resource vs. installed |
| Resource missing | Clear `null` diagnostic | Never crash silently |
| Remove registered transformer | Returns `true` | Do not claim runtime restored |
| Second removal | Returns `false` when registration gone | Do not treat as undo signal |
| Call method after remove | Remains modified in fixture | Behavioral assertion |
| Retransform after remove | Baseline restored only in controlled setup | Account for remaining transforms |
| Redefine patched bytes | Method returns patched value | Capabilities, modifiable, schema |
| Redefine original bytes | Method returns baseline | Verified provenance |
| Redefine unsupported schema | Fails cleanly without reporting success | Isolated test process |
| Non-capable transform reapplied | May retain transformed output | Test multi-layer pipeline |
| Concurrent class loading/remove | Late callbacks may arrive | Defensive transformer lifecycle |
| Java 24+ classfile parser | Class name/version/methods valid | Do not compile with `--release 17` |
| Invalid classfile header | Parser rejects | Do not check magic bytes alone |
| Wrong classfile version | Reports unsupported/mismatch | Verify target JDK |
| Multi-release JAR | Reads runtime-selected versioned resource | Test runtime JDK matrix |
| Custom classloader | Resource may be missing/different | Test actual loader paths |
| Hidden/dynamically generated class | Do not assume `.class` resource exists | Use provenance/callbacks |
| Class loader duplication | Two runtime classes sharing name, different loaders | Correlate identity |
| Active method frame during patch | Old frame may continue old bytes | Test new invocations |
| Static field state after redefine | Not reset | Separate state migration |
| JDK 17/21/24/26 | Verify APIs/examples per target | Explicit `--release` values |
| Security | No arbitrary bytecode upload endpoint | Trust, auth, audit |
| Performance | Bounded callback overhead | Benchmark/canary |
| No agent loaded | Fails with clear guidance | Never dereference null `Instrumentation` |
| Startup failure | Root cause visible | Never swallow errors |
| Cleanup | Transformer unregistered, resources released | `finally`/owner handles |

### 11.1. A good test verifies behavior, not callbacks alone

For example, `callback count = 1` does not prove transformed bytes passed verification and were installed. If the method still returns the original value, the cause could be returning `null`, a wrong filter, the class loading earlier, caller constant inlining, or multi-agent interference. The demo asserts both callback count and `SampleTarget.value()` for higher confidence.

### 11.2. Avoid out-of-context constant inlining

When testing constant transformation, edit a **method body** or read a runtime method return as in our fixture. Never test with `public static final String MESSAGE = "ORIGINAL_VALUE"` read via `Caller.MESSAGE`: `javac` can inline compile-time constants into the caller, misleading you into thinking redefinition failed even though the target class changed. The demo invokes `SampleTarget.value()`, not a `public static final String` field.

### 11.3. Launch a fresh JVM for each critical scenario

Class-loading state and transformer registrations pollute subsequent tests. Negative cases — corrupt bytes, unsupported schemas, duplicate registrations, dynamic loading limits — should run in **separate test processes with timeouts**, never mixed into production apps or shared static build processes. Verify exit code, stdout/stderr, file outputs, and cleanup after every run.

## 12. Class file validity and common failures

### 12.1. `ClassFormatError`

If transformed bytes are not a valid classfile, the JVM can throw `ClassFormatError`. Never downgrade this into a mild log warning and pretend the class was instrumented. Verify:
- Header/magic/version;
- Constant pool indices and modified UTF-8 entries;
- Method code/stack map frames;
- Name/loader/module compatibility;
- Binary class name matching target;
- Code length/limits;
- No violations of structural redefinition limits.

### 12.2. `UnmodifiableClassException` and unsupported operations

`isModifiableClass(Target.class) == true` does not guarantee every operation succeeds. `retransformClasses` and `redefineClasses` also depend on optional JVM/agent capabilities. If a class is unsupported, `UnmodifiableClassException`; if an operation or structural change is unsupported, `UnsupportedOperationException`. Check documented capabilities and policies first, yet still handle exceptions at execution time.

### 12.3. `UnsupportedClassVersionError`

A classfile whose major version exceeds what the JVM supports fails to load. For Java 17+ compatibility tests, compile baselines with `--release 17` so they run on JDK 17; only `ClassFileInspectionDemo` needs `--release 24`. Never "bump the major version" by overwriting two header bytes without compiling target semantics.

### 12.4. `NoClassDefFoundError` and classpath/JAR packaging

An agent JAR missing the anonymous transformer `LabAgent$1.class` can break `premain`. When packaging is the root cause, do not blame `isModifiableClass` or claim the JVM forbids instrumentation. Use `jar --list --file lab-agent.jar` to inspect entries.

### 12.5. Classfile resource read failures

`getResourceAsStream` can return `null`; `Files.readAllBytes` can throw `IOException`; JAR entries can change. When an artifact cannot be read, report **resource unavailable**, the source path, and permitted loader/module context, and skip optional inspection. Never fabricate bytes from `new byte[0]` and feed them into parsing or redefinition.

### 12.6. Multi-release JARs / wrong classloader

In a JAR containing `META-INF/versions/XX/...`, the runtime may load a version-specific entry. Reading the root entry directly may mismatch the runtime definition. Two custom classloaders can also define the same binary class name with different bytecode. Always correlate **`Class` identity** with **actual resource selection**.

### 12.7. Hidden classes and dynamically generated classes

A hidden class or on-the-fly generated implementation may have no stable `.class` resource. `Class.getResourceAsStream` does not conjure source artifacts out of thin air. The Instrumentation API imposes specific restrictions on hidden classes; use Java-supported diagnostics and appropriate instrumentation hooks instead of extracting bytecode via unsupported internals.

### 12.8. Transformer exceptions do not halt the entire pipeline

A transformer throwing `IllegalClassFormatException` does not guarantee class loading aborts; per contract, a transformer exception behaves like returning `null` for that step while downstream transformers keep running. For mandatory agents, design an **explicit health/fail policy** where outcomes are observed rather than assuming `throw` inside `transform` is fail-closed.

## 13. Operational safety: managing agents, bytecode, logging, and shutdown

### 13.1. Instrument only authorized classes

Agents possess broad privileges. Never loop over `getAllLoadedClasses()` to retransform every class. Filter by namespace, classloader/module, and version, and avoid JVM core classes or the agent's own classes due to recursive classloading, verification, and synchronization hazards.

### 13.2. Never expose a remote arbitrary-transformer endpoint

Never allow clients to upload arbitrary `.class`/JAR files and invoke `redefineClasses` on a production process. Bytecode is executable code and poses a severe attack surface. If remote agent management is required, enforce signed/trusted artifacts, authenticated admin workflows, authorization, auditing, provenance, and a rollback plan.

### 13.3. Never dump raw bytecode into logs

Classfile bytes can contain source strings, business logic, internal endpoints, or sensitive literals. Default logs should record **hashes, major version, class identity, counts, and reason codes** rather than full byte arrays. Store original-byte snapshots only if genuinely required for rollback, protected by encryption, retention limits, and quotas.

### 13.4. Transformer performance

Transformers run on the critical path of class loading. Avoid:
- network I/O inside callbacks;
- loading new classes that risk recursion;
- complex locks;
- regex scans across every class;
- allocating hundreds of MB per class;
- serializing full bytecode into telemetry;
- synchronous remote config fetches.

Apply a fast allowlist filter (internal class name) before parsing/transforming. The test patches only `SampleTarget` and returns `null` for everything else.

### 13.5. Startup `-javaagent` vs. dynamic attach

This lesson uses **startup `-javaagent`**, which is cleanly supported by the Java platform. Dynamic agent loading faces stricter policies on modern JDKs to protect JVM integrity (JEP 451 / JDK 21 onward). Never design tests that succeed only when unrestricted attach is enabled; when attach is needed, obtain admin authorization and check JDK/version behavior.

### 13.6. Rollback and redeployment

When a transformer causes a production incident:
- Disable/roll back the agent artifact in your deployment control plane;
- Never call `removeTransformer` alone and assume code has reverted;
- Use controlled retransform/redefine **only when certain** of source bytes, pipeline, and VM support;
- When safe recovery cannot be guaranteed, **restarting the JVM with the clean agent version** is often simpler and more reliable;
- Verify business behavior, health, latency, and error rates after rollback.

## 14. Troubleshooting table

| Symptom | Possible cause | Verification / fix |
| --- | --- | --- |
| Missing `agent-started` | Wrong manifest/`Premain-Class`/`-javaagent` | Check command line, JAR manifest, and stderr |
| `ClassFileTransformer` not called | Target loaded before registration; wrong filter | Verify startup registration and internal class name |
| Callback count 1, behavior unchanged | Transformer returned `null`/bytes rejected/inlining | Test method return + verify |
| `isModifiableClass == true` yet retransform failed | Agent lacks capability / invalid bytecode | Check `isRetransformClassesSupported` and exception |
| `addTransformer(t, true)` failed | Missing `Can-Retransform-Classes` + JVM support | Fix manifest; test target JVM |
| `removeTransformer` returned `true` yet value stays changed | **Expected per contract**: unregisters only | Plan controlled retransform/redefine if restore needed |
| `removeTransformer` returned `false` | Instance not registered / already removed | Check ownership; avoid overwriting reference |
| Transformer receives callbacks after `remove` | Concurrency / in-flight definition | Defensive lifecycle and quiescence |
| Retransform fails to restore original | Non-capable prior transforms reapplied or class was redefined | Inspect pipeline and latest redefinition provenance |
| Redefine with original bytes fails to restore | Wrong artifact/classloader or active transformer | Verify exact bytes/class identity; disable conflicting transformers |
| `getResourceAsStream` returns `null` | No resource exposed / custom loader / generated class | Use known artifact path / callback provenance |
| Resource shows `ORIGINAL` while runtime returns `MODIFIED` | **Normal**: artifact differs from installed definition | Test behavior; do not confuse sources |
| `ClassFile` import fails to compile on JDK 17 | Class-File API starts in Java 24 | Use JDK 24+ or a parser library for Java 17 |
| Parser accepted header yet deeper traversal fails | Lazy parsing / malformed classfile | Traverse relevant structures; handle `IllegalArgumentException` |
| Major version is not 61 | Not compiled with `--release 17` / wrong file | Check build target and artifact version |
| `ClassFormatError` on transform | Bad constant pool/bytecodes/stack maps | Use valid parser/rewriter and isolated tests |
| `UnsupportedClassVersionError` | Classfile newer than runtime | Compile with matching `--release` |
| `NoClassDefFoundError LabAgent$1` | Missing inner class in agent JAR | Package compiled nested classes |
| `UnmodifiableClassException` | Class ineligible | Check target via `isModifiableClass` |
| Agent slows down JVM | Heavy transformer / hitting all classes | Allowlist, benchmark, lower overhead |
| Conflicts with second agent | Different transformer order/definitions | Integration tests, scoping, version control |
| Active stack retains old behavior | Old frames continue old bytecodes | Test new invocations and business lifecycle |
| Static counter does not reset after redefine | Static state preserved | Separate state reset/migration from class redefinition |
| Bytecode logs expose secrets | Overcollection | Log hashes/provenance instead of raw bytes |

## 15. Production scenario: do not confuse reverting a class with recovering a system

A service using an agent to time `CheckoutService` experiences a performance regression. Broken response:

~~~text
1. removeTransformer(agentTransformer) returns true
2. Set status = "ROLLED_BACK"
3. Skip verifying class behavior afterward
4. Error rate keeps climbing
~~~

This is an **anti-pattern example**, not real execution logs. Because the transformed method may still be running in the JVM, the `"ROLLED_BACK"` status lacks evidence.

Correct workflow:

~~~text
1. Isolate the offending class/method and agent version
2. Verify permissions/capabilities, affected loaders, and hashes
3. Quiesce/canary to limit blast radius; halt new rollout
4. Remove/disable transformer to block future effects
5. Choose restore strategy:
   - retransform in a known pipeline, or
   - redefine with authentic baseline classfile, or
   - restart/redeploy JVM if consistency cannot be guaranteed
6. Verify method behavior and business invariants
7. Monitor latency/errors/throughput/GC and log signals
8. Record audit trail and rollback steps in case regression returns
~~~

This is an operational workflow, not runnable Java code. Never auto-roll back by injecting unverified arbitrary bytes. For security-critical agents, missing instrumentation coverage may also require **failing closed** rather than "skipping and continuing" when policy dictates.

## 16. Self-assessment questions

**1.** Does `removeTransformer(transformer)` revert an already-loaded class?

**Answer:** No. It only removes the registration; the transformed class definition can remain active.

**2.** What does `removeTransformer` returning `true` mean?

**Answer:** A matching transformer registration was found and removed; it does not mean runtime bytes were restored.

**3.** Can a transformer still be invoked after removal?

**Answer:** Yes, due to concurrent/in-flight class loading; write defensive callbacks.

**4.** What does returning `null` from `transform(...)` mean?

**Answer:** No replacement bytes are proposed by that transformer; it does not abort class loading.

**5.** If a transformer throws an exception, does the JVM stop the pipeline?

**Answer:** Not necessarily; per contract downstream transformers still run, and the thrown exception acts like a `null` transform in effect.

**6.** Is the second transformer's `classfileBuffer` always the original bytes?

**Answer:** No, it can be the output emitted by the first transformer.

**7.** Why did the demo use `input.clone()`?

**Answer:** To avoid mutating the JVM-supplied input buffer; transformers must return new bytes per contract.

**8.** Does `retransformClasses` always restore the very first artifact?

**Answer:** No. It reapplies non-retransform-capable transformations and active capable transformers per rules; initial bytes may come from the most recent redefinition.

**9.** In the demo, why did `retransform` after `remove` restore baseline?

**Answer:** Only one capable transformer touched the target and was removed; the baseline remained the originally compiled bytes.

**10.** How does `redefineClasses` differ from `retransform`?

**Answer:** Redefine supplies new classfile bytes via `ClassDefinition`; retransform re-runs the transformation pipeline.

**11.** After redefine, do static fields automatically reset?

**Answer:** No; static state values remain and the class initializer does not automatically re-run.

**12.** Do active stack frames immediately execute new bytecode?

**Answer:** Not guaranteed; active frames may finish old bytecodes while new invocations execute the new definition.

**13.** Why does the `SampleTarget.class` resource still hold `ORIGINAL` while the method returns `MODIFIED`?

**Answer:** The resource is the classpath artifact, not the transformed class definition installed in the JVM.

**14.** Is there a public `Class#getClassFileBytes()`?

**Answer:** No. Reflection and `getAllLoadedClasses` do not expose live running classfile bytes.

**15.** When does `getResourceAsStream("X.class")` return `null`?

**Answer:** For custom/generated/hidden classes, loaders not exposing resources, module/resource policies, or missing files.

**16.** Does `CAFEBABE` magic prove a classfile is valid?

**Answer:** No. It is just a header signature; you must check parsing/versions/verification and metadata consistency.

**17.** Major version `61` corresponds to which classfile target?

**Answer:** Java 17.

**18.** Since which Java version is `ClassFile.of().parse(bytes)` standardized?

**Answer:** Java 24; it does not exist in the Java 17 standard library.

**19.** Does parsing a file with `ClassFile` modify the running JVM?

**Answer:** No. It only builds a model from bytes; modifying a loaded class requires `Instrumentation` and JVM capabilities.

**20.** Why did the demo patch equal-length strings?

**Answer:** Solely to preserve constant-pool layout in a controlled fixture; not a safe production transformation pattern.

**21.** Why did `LabAgent$1.class` have to be packaged into the agent JAR?

**Answer:** Because the anonymous inner class transformer compiles into a separate class file.

**22.** To modify an already-loaded class, is `addTransformer(t, true)` alone enough?

**Answer:** No. You must invoke `retransformClasses` or `redefineClasses` when supported by the JVM; `addTransformer` only registers the callback.

**23.** What should you verify beyond callback count?

**Answer:** Artifact integrity, class identity/loader, installed behavior, bytecode validity, errors, and safe restoration.

**24.** Can a multi-release JAR cause reading the wrong source bytes?

**Answer:** Yes. You must match the runtime-selected class resource/version and defining loader.

**25.** Should an agent call `getAllLoadedClasses()` and transform every class?

**Answer:** No. Allowlist targets, skip unsupported/platform/hidden classes, enforce budgets, and run security reviews.

**26.** When a transformation causes errors and safe restoration is uncertain, what is the safest response?

**Answer:** Halt the rollout and restart/redeploy with a clean artifact, verifying behavior and metrics rather than pretending `removeTransformer` rolled back.

### Practice exercises

1. Build `SampleTarget.java` and run `javap -v` to observe major version 61.
2. Run `TransformationLifecycleDemo` on JDK 17+ and explain the output at every stage.
3. Remove the `retransformClasses` call in the fixture and observe why post-remove remains modified.
4. Change `removeTransformer` to remove the same object twice, confirming `true` then `false`; add tests in a separate process.
5. Register a `canRetransform=false` transformer alongside a capable transformer and observe reapplication semantics (separate test process).
6. Make the transformer return `null` instead of patched bytes and verify original behavior.
7. Change the target name filter to a nonexistent name and assert callback counts/behavior.
8. Register the transformer only after `SampleTarget` has loaded, then use `retransformClasses` to apply the transform.
9. Print CRC32/SHA-256 of the original resource and callback bytes instead of raw byte arrays.
10. Omit `LabAgent$1.class` from a test JAR and explain the packaging failure (never on a production agent).
11. Build a manifest omitting `Can-Retransform-Classes` and inspect capability/exceptions in an isolated test.
12. Build a manifest omitting `Can-Redefine-Classes` and inspect redefine availability.
13. Run `ClassFileInspectionDemo` on JDK 24+ and explain `ClassModel.majorVersion`.
14. Parse a malformed byte array and assert `IllegalArgumentException`.
15. Add a check on the class name in the class model rather than magic/version alone.
16. Move `SampleTarget` into package `com.example.lab` and update resource path/internal name.
17. Build a custom class loader that defines bytes without exposing resources; observe `getResourceAsStream == null`.
18. Create two classloaders loading the same binary name with different bytes, proving provenance must track loader identity.
19. Run multiple transformers in a deterministic order and inspect the second transformer's input.
20. Write a test where a callback throws `IllegalClassFormatException` and observe class loading continuing per contract.
21. Build an integration test with an active method frame during redefinition, observing old vs. new invocations.
22. Attempt redefinition with original bytes of the wrong class in an isolated JVM and catch the resulting error.
23. Test the late-callback race when `removeTransformer` runs concurrently with class loading.
24. Write a rollback playbook covering unregistering, restore/redeploy, and post-rollback behavioral checks.
25. Test Java 17/21/24/26 compatibility, isolating `java.lang.classfile` imports to Java 24+ modules/tools.
26. Write a validation layer checking artifact SHA-256 + class name + major version before redefinition.
27. Compare the advantages of a standard parser/rewriter against raw constant-pool byte find/replace.
28. Audit access controls, logging, and retention for class bytes inside your organization's instrumentation agents.
29. Benchmark classloading time for a no-op transformer vs. a transformer parsing all classes.
30. Enforce a namespace/`ClassLoader`/module allowlist and assert out-of-scope classes never change behavior.

## 17. Official sources still current

- [Oracle Java SE 26 — Instrumentation](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): adding/removing transformers, retransform/redefine, capabilities, class eligibility, loaded classes.
- [Oracle Java SE 26 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): callback signatures, transform ordering, `classfileBuffer` ownership, `null`/exception semantics.
- [Oracle Java SE 26 — ClassDefinition](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): target class + replacement bytes.
- [Oracle Java SE 26 — IllegalClassFormatException](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/IllegalClassFormatException.html): malformed classfiles in transform callbacks.
- [Oracle Java SE 26 — UnmodifiableClassException](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/UnmodifiableClassException.html): restricted target classes.
- [Oracle Java SE 26 — java.lang.instrument package](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/package-summary.html): startup agents, manifests, dynamic attach policies.
- [Oracle Java SE 26 — ClassFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassFile.html): Java 24+ parse/build/transform API.
- [Oracle Java SE 26 — ClassModel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassModel.html): internal class name, `majorVersion`, fields/methods, lazy models.
- [Oracle Java SE 26 — java.lang.classfile package](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html): classfile reading/writing patterns, parser nuances.
- [Oracle Java SE 26 — ClassLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html): class loading/resource lookup.
- [Oracle Java SE 26 — Class](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): reflection/runtime class identity.
- [Oracle Java SE 26 — Jar Tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html): manifest/JAR packaging.
- [Oracle Java SE 26 — javap Tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javap.html): bytecode and classfile disassembly.
- [Oracle Java SE 26 — Java Launcher](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `-javaagent` startup.
- [Oracle Java SE 17 — Instrumentation](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): Java 17 lab target availability.
- [Oracle Java SE 17 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): Java 17 callback contract.
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484): standard Class-File API since Java 24.
- [JEP 451 — Prepare to Disallow Dynamic Agent Loading](https://openjdk.org/jeps/451): Java agent loading and JVM integrity.
- [JVMS SE 26 — Class File Format](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html): magic, constant pool, versions, descriptors, and classfile structure.
- [Java SE 26 — Java Virtual Machine Tool Interface](https://docs.oracle.com/en/java/javase/26/docs/specs/jvmti.html): JVM TI retransform/redefine constraints, native tooling contracts.

**Summary:** To test Java instrumentation reliably, measure **(1) callbacks**, **(2) provenance-verified original/transformed bytes**, **(3) runtime method behavior**, and **(4) rollback behavior**. `removeTransformer` only removes the registration — it **does not** revert already-loaded classes. `retransformClasses` can restore within a **controlled pipeline**, yet you must account for reapplication of other transformers; `redefineClasses` can install original bytes if provenance and capabilities hold. `Class.getResourceAsStream` reads artifacts without guaranteeing installed bytes. On Java 24+, use **`ClassFile.of().parse(bytes)`** to inspect class files structurally, while Java 17+ can use resource streams/`javap` alongside independent startup agent tests. Always handle classloader/module/JDK versions, transformer concurrency, security, and validation — never fabricate a rollback from a single `"remove returned true"` log line.
