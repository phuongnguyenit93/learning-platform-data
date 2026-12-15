# Class Structural Modification Limits and Multi-ClassFileTransformer Interaction in Java

## 1. Goal: clearly distinguishing "changing bytecode" and "changing structure"

In a Java agent, a `ClassFileTransformer` can intercept class bytes before the JVM defines a class, or participate in the transformation chain when `retransformClasses` / `redefineClasses` is requested for an already-loaded class. This mechanism underpins observability, tracing, coverage, and profiling tools. However, **not all valid bytecode is accepted by the JVM to replace a running class**.

Two topics are studied together because they are closely intertwined:

1. **Structural limits when modifying already-loaded classes**: what edits are permitted on method bodies/constant pool versus prohibited edits on fields/methods/inheritance and record/sealed/nest metadata?
2. **Interaction among multiple transformers**: when 2–4 agents instrument the same class, in what order are bytes applied, which transformers are re-invoked during retransform, does removing a transformer restore bytecode, and how do you prove the chain ran properly?

This knowledge **remains valid in Java 17+**, cross-referenced against Java SE 25 APIs and the **JVM Tool Interface (JVMTI) 25** specification. Both hands-on labs are **runnable** without the Attach API or external libraries: Example 1 uses **Java 17+** to prove callback ordering; Example 2 uses **Java 24+** with the **standard Class-File API** to demonstrate four chained transformations producing real output, tests structural violations via both retransform and redefine, and verifies existing state survives intact after failure.

**Remember immediately:** the JVM may accept an instrumented classfile **before initial definition** even if it adds fields or methods; yet when **retransforming/redefining an already-loaded class**, changes that **alter class structure** face strict limits. Never equate "valid class bytes" with "hot swap will succeed".

~~~text
                     JVM starts with -javaagent
                                |
                         premain(agent, inst)
                                |
                Register ClassFileTransformer(s)
                                |
            +-------------------+-------------------+
            |                                       |
         Class load                         Already-loaded class
            |                                       |
       transform chain                         retransform
            |                                  or redefine
            |                                       |
       byte[] -> verify                      transform chain
            |                                       |
        define class                      verify + structural rules
            |                                       |
     Runtime method calls                   if valid -> install
                                                    |
                                          if violated -> reject,
                                          running class stays intact
~~~

This lesson distinguishes three flows:
- **Class load**: JVM defines the class from bytes after transformers run.
- **Retransform**: JVM re-runs the transform mechanism to update an already-loaded class.
- **Redefine**: caller supplies `ClassDefinition(clazz, newBytes)` to replace the current implementation; the transformer chain can still participate.

## 2. Current APIs and capabilities to request

| API | Role | Important notes |
| --- | --- | --- |
| `Instrumentation.addTransformer(t)` | Registers a **retransform-incapable** transformer | Equivalent to `addTransformer(t, false)` |
| `Instrumentation.addTransformer(t, true)` | Registers a **retransform-capable** transformer | Runtime must permit and manifest needs capability |
| `Instrumentation.removeTransformer(t)` | Removes one transformer registration | Does not automatically revert class bytes |
| `Instrumentation.isRetransformClassesSupported()` | Checks retransform capability | Depends on manifest **`Can-Retransform-Classes`** and JVM |
| `Instrumentation.retransformClasses(classes...)` | Updates loaded class definitions via transformation chain | Cannot change class structure beyond contract |
| `Instrumentation.isRedefineClassesSupported()` | Checks redefine capability | Depends on manifest **`Can-Redefine-Classes`** and JVM |
| `Instrumentation.redefineClasses(definitions...)` | Replaces class definitions with caller-supplied bytes | Does not allow arbitrary schema changes |
| `Instrumentation.isModifiableClass(clazz)` | Checks whether a specific class is modifiable | Does not guarantee any given new bytes are valid |
| `ClassDefinition` | `Class` object + replacement classfile bytes | Used for `redefineClasses` |
| `ClassFileTransformer.transform(...)` | Receives input bytes; returns new bytes or `null` | May be called across multiple threads |
| `java.lang.classfile.ClassFile` | Parses and rebuilds bytecode with a type-safe API | **Java 24+**, standardized by JEP 484 |
| `ClassTransform`, `CodeTransform` | Components selecting class methods and rewriting code elements | Java 24+ |
| `UnmodifiableClassException` | Class lacks permission/capability to be modified | Distinct from a rejected structural change |
| `UnsupportedOperationException` | Can occur when retransform/redefine is unsupported or a structural change is invalid | Check cause/JDK semantics |

**Modules:** `java.lang.instrument` belongs to `java.instrument`; `java.lang.classfile` belongs to `java.base` starting in Java 24. On Java 17 and Java 21, actual bytecode editing typically uses a reviewed library like ASM/Byte Buddy; JVM rules on retransform/redefine **still apply**. Do not take Java 24 Class-File API examples and compile them with `--release 17`.

### Manifest and capabilities

A startup agent runs with `Premain-Class`. If retransform or redefine is required:

~~~text
Manifest-Version: 1.0
Premain-Class: ChainAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true

~~~

This is the manifest for **Program 2**, not the only possible manifest. An observation-only agent that never redefines **should not request extra permissions**. `Can-Retransform-Classes: true` is a capability request; the JVM may still not support it, so always check `isRetransformClassesSupported()` before registering with `true` or calling retransform.

With a startup agent:

~~~bash
java -javaagent:chain-agent.jar -cp chain-agent.jar ChainApp alternative/StructureTarget.class
~~~

This command is an example run inside the directory containing the lesson's JAR and replacement class bytes, **not a command downloading agents from the Internet**. A Java agent must be a trusted artifact explicitly configured by the JVM owner.

## 3. Class structure and method bytecode are two distinct layers

A classfile holds multiple groups of information:

~~~text
.class bytes
  magic, version, constant pool
  access flags
  this_class / super_class
  interfaces
  fields: name, descriptor, modifiers, attributes
  methods: name, descriptor, modifiers, Code attribute...
  class-level attributes: InnerClasses, NestHost/NestMembers,
                          Record, PermittedSubclasses, ...
~~~

**Changing a method body** can often be valid during retransform/redefine, for example:
- Adding counter/tracing span calls inside an existing method.
- Modifying bytecode instructions within a method while keeping descriptor/signature intact.
- Updating the constant pool, stack map info, and `Code` attributes validly.

Still, a modified method body must pass **classfile parsing, verification, linkage, and structural rules**. You cannot add a field and reference that new field from a method expecting the running JVM to accept it simply because the bytecode parser reported no errors.

### Structural changes restricted in JVMTI 25

For an **already-loaded class** under current JVMTI `RetransformClasses`/`RedefineClasses`, you cannot:
- Add, remove, or rename fields;
- Add, remove, or rename methods;
- Change method signatures/descriptors;
- Change method/field/class modifiers violating JVMTI restrictions;
- Change inheritance, superclass, or list of interfaces;
- Change `NestHost` and `NestMembers` attributes;
- Change the `Record` attribute of records;
- Change the `PermittedSubclasses` attribute of sealed classes.

These restrictions are specified in **JVMTI 25**; do not assume every runtime relaxes them or that a future version preserves every detail verbatim. A class being reported modifiable by the JVM does not mean fields or new methods can be added via `retransformClasses`. <https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html>

| What changes in an already-loaded class? | General expectation on retransform/redefine |
| --- | --- |
| Changing a literal in an existing method body | **Can be valid** if bytecode is valid |
| Adding tracing at entry/exit of an existing method | Can be valid; requires valid verifier/exception paths |
| Restructuring constant pool | Can be valid within compatibility limits |
| Adding instance field `long callCount` | **Rejected** |
| Adding static field `Counter METRICS` | **Rejected** |
| Removing/renaming a field | **Rejected** |
| Adding new method `getMetrics()` | **Rejected** |
| Changing descriptor `foo(I)I` to `foo(J)I` | **Rejected** |
| Changing superclass or implemented interfaces | **Rejected** |
| Changing `public`/`private`/`final` modifiers covered by structural rules | **Rejected** |
| Changing `NestHost`/`NestMembers` | **Rejected** |
| Changing `Record`/`PermittedSubclasses` metadata | **Rejected** |
| Returning a different class name than target | `NoClassDefFoundError` or linkage failure |
| Classfile version unsupported by JVM | `UnsupportedClassVersionError` |
| Changing structure **before initial definition** | Can be valid if overall class bytes and dependencies are valid |

### Why does Java enforce these limits?

An already-loaded class has:
- `Class<?>` identity and vtables/interface dispatch established by the JVM;
- Live object instances with managed field layouts and offsets;
- Initialized static fields and class initialization state;
- References from JIT-compiled code, active stack frames, and method metadata;
- Reflection, method handles, `invokedynamic`, nest/access control, and module linking.

Allowing fields to be added/removed or inheritance changed mid-flight would make object layouts, references, dispatch, and stack frames inconsistent. Hence **retransform/redefine is not hot schema migration**. To change a data model or class hierarchy, the proper deployment strategy is usually **building/redeploying a new version** (and managing data migration) rather than forcing edits into a running class.

### A minimal illustration

~~~java
// Currently loaded definition:
final class StructureTarget {
    private int original = 7;
    int read() { return original; }
}
~~~

This snippet is a package-private class that can live in a Java file in the same package. Once loaded, replacement bytes with the same binary name yet **adding**:

~~~java
// Replacement bytes intended after class is loaded:
final class StructureTarget {
    private int original = 7;
    private int added = 9; // Added field: invalid for redefine/retransform.
    int read() { return original; }
}
~~~

These two same-named definitions must be compiled into **two separate output directories**, not in the same compilation unit. The complete example in Section 8 compiles the alternative class file separately and tries applying it to the loaded class. On OpenJDK 24 the outcome is **rejected**, and both the old object and old class structure remain intact.

## 4. Interaction across multiple transformers: four groups, not a global FIFO queue

Per Java SE 25 `ClassFileTransformer` Javadoc, the JVM applies transformations across **four groups**:

1. **Retransformation-incapable Java transformers** (`addTransformer(t, false)`).
2. **Retransformation-incapable native transformers** (JVMTI `ClassFileLoadHook`).
3. **Retransformation-capable Java transformers** (`addTransformer(t, true)`).
4. **Retransformation-capable native transformers** (JVMTI `ClassFileLoadHook`).

**Within each group**, transformers are invoked in **registration order**. However, registering a capable transformer before an incapable one does not make the capable transformer run before the incapable one.

### Example intentionally interleaving registration

~~~java
inst.addTransformer(capable1, true);     // C1 registered first.
inst.addTransformer(incapable1, false);  // I1 registered second.
inst.addTransformer(capable2, true);     // C2 registered third.
inst.addTransformer(incapable2, false);  // I2 registered last.
~~~

Snippet inside `premain` given `inst` and four callbacks. With only **Java transformers**, when defining a new class the execution order is:

~~~text
Registration: C1, I1, C2, I2
Load-time execution: I1 -> I2 -> C1 -> C2
~~~

Not `C1 -> I1 -> C2 -> I2`. Example 1 below records this exact order so nothing rests on guesswork.

### How the `byte[]` chain flows

~~~text
Original classfile bytes
          |
          v
    transformer I1
          | return new byte[] or null
          v
    transformer I2
          | sees output after I1
          v
    transformer C1
          | sees output after I1 + I2
          v
    transformer C2
          | sees output after I1 + I2 + C1
          v
    JVM verify + define class
~~~

When a transformer returns a new `byte[]`, those bytes become the **input `classfileBuffer` of the next transformer**. Returning `null` indicates no modification, so the chain proceeds with the current bytes. Never mutate input `classfileBuffer` in place; construct new bytes using an appropriate API.

**Downstream transformers see upstream transformers' effects**, so the pipeline is not four independent transforms merged automatically by the JVM. Two transformers modifying the same method can depend on, overwrite, or invalidate each other's output when combined.

## 5. On retransform: the incapable group is not re-invoked

This is the most important technical detail to remember.

When calling:

~~~java
instrumentation.retransformClasses(ChainTarget.class);
~~~

the JVM starts from a representation of the initial classfile bytes (or the bytes from the **most recent redefinition**). Per Javadoc, for every **retransformation-incapable** transformer, the JVM **reuses the result** of its prior load/redefine transformation **without calling `transform(...)` again**. Capable transformers are **re-invoked** by group and registration order.

~~~text
At class definition:
   BASE -> I1 -> ONE -> I2 -> TWO -> C1 -> THREE -> C2 -> FOUR
   callbacks: load:I1, load:I2, load:C1, load:C2

At retransform:
   source bytes -> (reapply saved I1/I2, NO callbacks)
                -> TWO -> C1 -> THREE -> C2 -> FOUR
   callbacks: redo:C1, redo:C2
~~~

**Subtle note:** the "initial" bytes supplied during retransformation **are not guaranteed byte-for-byte identical to the original `.class` file on disk**. The JVM may normalize constant pool layout and certain attributes/ordering. Instrumentation code must parse per the classfile specification rather than doing byte-for-byte comparisons against the original artifact.

### Do not confuse the three "reapply" scenarios

| Event | Incapable Java transformers | Capable Java transformers |
| --- | --- | --- |
| New class load | `transform(...)` invoked | `transform(...)` invoked |
| `redefineClasses(...)` | `transform(...)` invoked | `transform(...)` invoked |
| `retransformClasses(...)` | **Not called**; JVM reuses prior result | **`transform(...)` called again** |

Native transformer groups follow the Javadoc group ordering, yet these pure-Java examples install no native JVMTI agents. Do not claim a Java-only demo verified native ordering when no native transformers were present.

### Transformer chains must not break structural rules

If transformer `I1` adds a field during **initial definition**, the JVM can define the class with the new field if the bytes are valid. Thereafter, `C1`/`C2` and any retransform/redefine must emit a **schema compatible with that loaded class**. They cannot omit the field or alter descriptors expecting the JVM to rearrange object layout dynamically.

## 6. Runnable Java 17+ demo #1: verifying callback order with four transformers

The first demo uses **only the Java standard library**, with no bytecode-writing library and no behavior changes. Each transformer filters for `ObservedClass`, logs its ID to a `CopyOnWriteArrayList`, and returns `null`. Because it leaves bytes untouched, the output is crystal clear:

- At load, despite registering `C1, I1, C2, I2`, callbacks are `I1, I2, C1, C2`.
- At retransform, only capable `C1, C2` receive callbacks.
- `value()` returns `5` both before and after.
- Requires JDK 17+, manifest `Can-Retransform-Classes: true`, and runtime support.

### `OrderOnlyAgent.java`

~~~java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public final class OrderOnlyAgent {
    private static Instrumentation instrumentation;
    private static final List<String> calls = new CopyOnWriteArrayList<>();

    static ClassFileTransformer observer(String id) {
        return new ClassFileTransformer() {
            @Override public byte[] transform(Module module, ClassLoader loader,
                    String name, Class<?> redefining, ProtectionDomain domain,
                    byte[] originalBytes) {
                if ("ObservedClass".equals(name)) {
                    calls.add((redefining == null ? "load:" : "redo:") + id);
                }
                return null; // Observe only, preserve bytecode.
            }
        };
    }

    public static void premain(String options, Instrumentation inst) {
        instrumentation = inst;
        if (!inst.isRetransformClassesSupported()) {
            throw new IllegalStateException("Retransform unavailable");
        }
        // Deliberately interleaved registration order.
        inst.addTransformer(observer("C1"), true);
        inst.addTransformer(observer("I1"), false);
        inst.addTransformer(observer("C2"), true);
        inst.addTransformer(observer("I2"), false);
    }

    public static String calls() {
        return String.join(",", calls);
    }

    public static void clear() {
        calls.clear();
    }

    public static void retransform(Class<?> target) throws Exception {
        if (!instrumentation.isModifiableClass(target)) {
            throw new IllegalStateException("Target not modifiable");
        }
        instrumentation.retransformClasses(target);
    }
}
~~~

### `OrderOnlyApp.java`

~~~java
public final class OrderOnlyApp {
    public static void main(String[] args) throws Exception {
        ObservedClass observed = new ObservedClass();
        System.out.println("class method before: " + observed.value());
        System.out.println("load calls: " + OrderOnlyAgent.calls());
        OrderOnlyAgent.clear();
        OrderOnlyAgent.retransform(ObservedClass.class);
        System.out.println("class method after: " + observed.value());
        System.out.println("retransform calls: " + OrderOnlyAgent.calls());
    }
}

final class ObservedClass {
    int value() {
        return 5;
    }
}
~~~

### `ORDER.MF`

~~~text
Manifest-Version: 1.0
Premain-Class: OrderOnlyAgent
Can-Retransform-Classes: true

~~~

### Compile and run

~~~bash
mkdir out17
javac --release 17 -d out17 OrderOnlyAgent.java OrderOnlyApp.java
jar --create --file order-only-agent.jar --manifest ORDER.MF -C out17 .
java -javaagent:order-only-agent.jar -cp order-only-agent.jar OrderOnlyApp
~~~

Run in a fresh directory with JDK 17+ (works in PowerShell too). `-javaagent` causes the JVM to call `premain` before `OrderOnlyApp.main`. On a VM lacking retransform support, the example intentionally **fails with a capability message** rather than misreporting an ordering bug.

**Exact stdout verified** on **OpenJDK 24.0.2** with `javac --release 17`:

~~~text
class method before: 5
load calls: load:I1,load:I2,load:C1,load:C2
class method after: 5
retransform calls: redo:C1,redo:C2
~~~

### Reading the results

`load:I1,I2,C1,C2` proves **group priority** overrides interleaved registration. `redo:C1,C2` proves only retransform-capable transformers re-run, while incapable `I1/I2` receive no callbacks. `class method after: 5` proves **returning `null`** leaves bytecode untouched even when `retransformClasses` succeeds.

**Never confuse callback count with method invocation count.** `ClassFileTransformer.transform` runs when the classfile is defined/redefined/retransformed, **not every time `ObservedClass.value()` is called**. To measure method latency in production, inject runtime telemetry instructions or use a proven instrumentation library.

## 7. Using the Java 24+ Class-File API to actually modify bytecode

Since **Java 24**, JEP 484 made `java.lang.classfile` a **standard API** (no longer preview). It supports parsing and rebuilding classfiles with `ClassFile`, `ClassTransform`, `CodeTransform`, and `ConstantInstruction.LoadConstantInstruction`.

To prove bytes genuinely flow down the transformer chain, Example 2 uses four stages updating a single string literal inside an **existing method**:

~~~text
Initial target code returns "BASE".

I1: "BASE"  -> "ONE"
I2: "ONE"   -> "TWO"
C1: "TWO"   -> "THREE"
C2: "THREE" -> "FOUR"

Final result at class load: "FOUR".
Result after retransform with C1/C2: "FOUR".
Removing C2 does NOT change class immediately: still "FOUR".
Next retransform after removing C2: "THREE".
~~~

**No fields or methods are added** to `ChainTarget` in the chain, so it is a body-only transform eligible for retransformation. Each transformer constructs **a new `byte[]`** via the Class-File API without mutating input bytes or using regexes on classfile binaries.

### Why replace a string literal instead of injecting a telemetry hook?

This is a **short, deterministic functional probe** making chained transform order immediately visible; it is not a recommended production pattern. In observability tools, transformers should inject counters, span/timer hooks, and exception handling **without altering business return values**. Replacing `"BASE"` with `"FOUR"` here solely verifies the chain modifies bytecode.

### Example constraints

- Requires **JDK 24+** to compile the agent using the Class-File API.
- Targets one specific class `ChainTarget` in the **unnamed module**, touching no internal JDK classes.
- Filters by internal name for simplicity; production also checks classloader/module/descriptor to avoid colliding across classloaders.
- The test JVM must support both retransform and redefine per the manifest.
- `UnsupportedOperationException` on adding a field was verified on HotSpot OpenJDK 24.0.2; other providers may signal errors differently, yet JVMTI structural limits still apply.

## 8. Runnable Java 24+ demo #2: chaining, removal, and structural violations

Three source files placed at their respective paths:
- `ChainAgent.java` and `ChainApp.java` in the main directory;
- `AlternativeStructureTarget.java` in the same main directory, **compiled separately** into `alternative/`.

`ChainApp.java` already defines the **initial `StructureTarget`**; `AlternativeStructureTarget.java` provides a **second definition with the same binary name** plus **an added field**. Never compile both into the same output directory simultaneously.

### `ChainAgent.java`

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.instruction.ConstantInstruction;
import java.lang.instrument.ClassDefinition;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.ProtectionDomain;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;

public final class ChainAgent {
    private static Instrumentation instrumentation;
    private static final List<String> events = new CopyOnWriteArrayList<>();
    private static ClassFileTransformer secondCapable;
    private static volatile byte[] attemptedNewStructure;

    static ClassFileTransformer stage(String id, String oldText, String newText) {
        return new ClassFileTransformer() {
            @Override
            public byte[] transform(Module module, ClassLoader loader, String name,
                    Class<?> redefining, ProtectionDomain domain, byte[] input) {
                if (!"ChainTarget".equals(name)) return null;
                events.add((redefining == null ? "load:" : "redo:") + id);
                AtomicInteger changes = new AtomicInteger();
                ClassFile classFile = ClassFile.of();
                byte[] output = classFile.transformClass(classFile.parse(input),
                        ClassTransform.transformingMethodBodies(
                                m -> m.methodName().equalsString("value"),
                                (builder, element) -> {
                                    if (element instanceof
                                            ConstantInstruction.LoadConstantInstruction ins
                                            && oldText.equals(ins.constantValue())) {
                                        builder.ldc(newText);
                                        changes.incrementAndGet();
                                    } else {
                                        builder.with(element);
                                    }
                                }));
                if (changes.get() != 1) {
                    throw new IllegalStateException(id + " expected exactly one literal");
                }
                return output;
            }
        };
    }

    private static final ClassFileTransformer STRUCTURAL =
            new ClassFileTransformer() {
                @Override
                public byte[] transform(Module module, ClassLoader loader,
                        String name, Class<?> redefining,
                        ProtectionDomain domain, byte[] original) {
                    if ("StructureTarget".equals(name)
                            && redefining != null && attemptedNewStructure != null) {
                        return attemptedNewStructure.clone();
                    }
                    return null;
                }
            };

    public static void premain(String args, Instrumentation inst) {
        instrumentation = inst;
        if (!inst.isRetransformClassesSupported()
                || !inst.isRedefineClassesSupported()) {
            throw new IllegalStateException("Both capabilities required for demonstration");
        }
        inst.addTransformer(stage("C1", "TWO", "THREE"), true);
        inst.addTransformer(stage("I1", "BASE", "ONE"), false);
        secondCapable = stage("C2", "THREE", "FOUR");
        inst.addTransformer(secondCapable, true);
        inst.addTransformer(stage("I2", "ONE", "TWO"), false);
        inst.addTransformer(STRUCTURAL, true);
    }

    public static String calls() {
        return String.join(",", events);
    }

    public static void clearCalls() {
        events.clear();
    }

    public static boolean removeC2() {
        return instrumentation.removeTransformer(secondCapable);
    }

    public static void retransform(Class<?> clazz) throws Exception {
        instrumentation.retransformClasses(clazz);
    }

    public static boolean isModifiable(Class<?> clazz) {
        return instrumentation.isModifiableClass(clazz);
    }

    public static boolean rejectedStructuralRetransform(Class<?> clazz, Path alt)
            throws Exception {
        attemptedNewStructure = Files.readAllBytes(alt);
        try {
            instrumentation.retransformClasses(clazz);
            return false;
        } catch (UnsupportedOperationException expected) {
            return true;
        } finally {
            attemptedNewStructure = null;
        }
    }

    public static boolean rejectedStructuralRedefine(Class<?> clazz, Path alt)
            throws Exception {
        byte[] replacement = Files.readAllBytes(alt);
        try {
            instrumentation.redefineClasses(new ClassDefinition(clazz, replacement));
            return false;
        } catch (UnsupportedOperationException expected) {
            return true;
        }
    }

    public static boolean removeStructural() {
        return instrumentation.removeTransformer(STRUCTURAL);
    }
}
~~~

### `ChainApp.java`

~~~java
public final class ChainApp {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: ChainApp alternative/StructureTarget.class");
        }
        ChainTarget chain = new ChainTarget();
        System.out.println("value after load: " + chain.value());
        System.out.println("load order: " + ChainAgent.calls());

        ChainAgent.clearCalls();
        ChainAgent.retransform(ChainTarget.class);
        System.out.println("value after retransform: " + chain.value());
        System.out.println("retransform callbacks: " + ChainAgent.calls());

        System.out.println("remove C2: " + ChainAgent.removeC2());
        System.out.println("value before another retransform: " + chain.value());
        ChainAgent.clearCalls();
        ChainAgent.retransform(ChainTarget.class);
        System.out.println("value after removing C2 and retransforming: " + chain.value());
        System.out.println("callbacks after C2 removed: " + ChainAgent.calls());

        StructureTarget shape = new StructureTarget();
        System.out.println("structure target modifiable: "
                + ChainAgent.isModifiable(StructureTarget.class));
        java.nio.file.Path alt = java.nio.file.Path.of(args[0]);
        System.out.println("extra field retransform rejected: "
                + ChainAgent.rejectedStructuralRetransform(StructureTarget.class, alt));
        System.out.println("extra field redefine rejected: "
                + ChainAgent.rejectedStructuralRedefine(StructureTarget.class, alt));
        System.out.println("original field count retained: "
                + (StructureTarget.class.getDeclaredFields().length == 1));
        System.out.println("original instance still works: " + (shape.read() == 7));
        System.out.println("structural transformer removed: "
                + ChainAgent.removeStructural());
    }
}

final class ChainTarget {
    String value() {
        return "BASE";
    }
}

final class StructureTarget {
    private int original = 7;

    int read() {
        return original;
    }
}
~~~

### `AlternativeStructureTarget.java` — replacement rejected by the JVM

~~~java
final class StructureTarget {
    private int original = 7;
    private int added = 9; // Schema change rejected by retransform/redefine.

    int read() {
        return original;
    }
}
~~~

Note: `AlternativeStructureTarget.java` is only a **source filename** to keep them separate; inside it, top-level class `StructureTarget` is package-private, so Java permits the filename to differ from the class name. Compiled output goes into `alternative/StructureTarget.class`, **outside** the application/agent JAR.

### `CHAIN.MF`

~~~text
Manifest-Version: 1.0
Premain-Class: ChainAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true

~~~

### Compile and run

~~~bash
mkdir out24
mkdir alternative
javac --release 24 -d out24 ChainAgent.java ChainApp.java
javac --release 24 -d alternative AlternativeStructureTarget.java
jar --create --file chain-agent.jar --manifest CHAIN.MF -C out24 .
java -javaagent:chain-agent.jar -cp chain-agent.jar ChainApp alternative/StructureTarget.class
~~~

**Important:** package only `out24` into the agent JAR and **keep `alternative/` off the classpath**; if the JVM loaded the replacement `StructureTarget.class` upfront, you could no longer test structural redefinition against the originally loaded definition. The app uses the variant path solely **to read bytes** via `Files.readAllBytes`.

**Exact stdout** verified on OpenJDK 24.0.2, `javac --release 24`:

~~~text
value after load: FOUR
load order: load:I1,load:I2,load:C1,load:C2
value after retransform: FOUR
retransform callbacks: redo:C1,redo:C2
remove C2: true
value before another retransform: FOUR
value after removing C2 and retransforming: THREE
callbacks after C2 removed: redo:C1
structure target modifiable: true
extra field retransform rejected: true
extra field redefine rejected: true
original field count retained: true
original instance still works: true
structural transformer removed: true
~~~

### Interpreting each result group

**1. `value after load: FOUR`:** proves class bytes **genuinely changed** along the chain. If transformers only logged callbacks and returned `null`, the method would still return `BASE`. Here the Class-File API rewrote the literal to `FOUR`.

**2. `load order: load:I1,load:I2,load:C1,load:C2`:** the JVM prioritizes the incapable group before capable, even though the agent registered `C1` before `I1`. Native transformers (if present) slot into the two native groups per Javadoc, though this demo uses no native agents.

**3. `retransform callbacks: redo:C1,redo:C2`:** `I1`/`I2` were not re-invoked. Yet output remains `FOUR`, proving the `TWO` output from incapable transformations was reused by the JVM and passed to `C1`/`C2`.

**4. `remove C2: true` + `value before another retransform: FOUR`:** removing a callback **does not immediately change installed bytecode**. If a monitoring agent injected runtime hooks, `removeTransformer` alone does not strip them.

**5. `value after removing C2 and retransforming: THREE`:** a subsequent retransform no longer includes `C2`, so the chain runs `I1`/`I2` (reused) + `C1`. This is **deliberate rollback via retransformation**, not automatic undoing by `removeTransformer`.

**6. `structure target modifiable: true`:** an ordinary target can be retransformed/redefined for valid method body edits. It **does not** mean the JVM allows adding an instance field.

**7. `extra field retransform rejected: true`:** capable transformer `STRUCTURAL` returned the alternate classfile adding field `added` for the loaded class. OpenJDK rejected the structural edit via `UnsupportedOperationException`.

**8. `extra field redefine rejected: true`:** passing the exact same alternate bytes straight into `Instrumentation.redefineClasses(new ClassDefinition(...))` was rejected again. Redefine capability does not waive schema limits.

**9. `original field count retained: true` and `original instance still works: true`:** no new class schema was installed; reflection still sees one field and the instance still returns `7`. JVM docs specify that when an operation fails, no classes in the batch are redefined/retransformed.

**10. `structural transformer removed: true`:** the demo cleans up the transformer used for the rejection probe without affecting other classes or restarting the application.

### Why isn't the caught exception just an accidental bug?

The code:
- Checked retransform/redefine capabilities in `premain`;
- Checked `isModifiableClass(StructureTarget.class)` and got `true`;
- Supplied replacement class bytes compiled by `javac` from a class with the **exact same binary name**;
- Differed structurally solely by adding **one instance field**;
- Caught `UnsupportedOperationException` per API in an intentional probe;
- Verified the original class and instance **remained intact** after rejection.

This differs from throwing `ClassFormatError` due to corrupted bytes or `NoClassDefFoundError` due to renaming a class. Those errors are worth testing in tooling too, yet should never be conflated into a "schema change rejected" assertion when the real cause is malformed bytes.

## 9. `ClassFileTransformer.transform` returning `null`, bytes, or exceptions

### Returning `null`

`return null` tells the JVM the transformer **did not alter the input class bytes**; downstream transformers still get their turn. `null` does not mean:
- Canceling the class definition;
- Rejecting loading the class;
- Disabling other transformers;
- Automatically rolling back prior transformations.

### Returning `byte[]`

When actually transforming, allocate **a new byte array** and return it. In Example 2, the Class-File API parses, transforms, and rebuilds class bytes; `builder.with(element)` passes unmodified elements through. Every output must remain structurally valid and compatible with the operation type (initial load vs. retransform/redefine).

### Exceptions from a transformer

Per Java SE 25 `ClassFileTransformer`, if a transformer throws an uncaught exception, subsequent transformers **are still called**, and the JVM still attempts to finish the load/redefine/retransform. For chaining purposes, the exception is treated **like returning `null`** for that callback. `IllegalClassFormatException` signals invalid classfiles for logging/debugging, **not a mechanism forcing the JVM to cancel all class loads**.

**However**, invalid bytes emitted by other transforms can cause verification/installation to fail. Do not rely on throwing an unchecked exception to "block" a sensitive class. An observability agent should usually:
- Filter class name/module/loader **before parsing**;
- Catch/record internal errors cleanly and return `null` if application safety takes precedence;
- Expose bounded-cardinality metrics like `transform_failed` / `transform_skipped`;
- Verify transformed class behavior in tests rather than assuming success when the bytecode pipeline threw exceptions.

If policy demands **fail closed**, build that gate at the deployment or application-authorization layer rather than assuming `throw` inside a transformer acts as enforcement.

### Registering the same transformer instance multiple times

`Instrumentation.addTransformer` allows registering **the same transformer object** multiple times, yet **strongly discourages it**. `removeTransformer(t)` removes only the **most recently added matching registration**, not necessarily "all registrations" if the same object was added repeatedly. For clean management:
- Create distinct instances with IDs;
- Give each registration a clear lifecycle owner;
- Keep references for cleanup;
- Remove only at shutdown or with a proper retransform/uninstrument plan.

## 10. Removing a transformer is not uninstrumenting

~~~text
T0: TransformTarget method currently returns "FOUR" via I1,I2,C1,C2
T1: inst.removeTransformer(C2) -> true
T2: Calling method again still returns "FOUR"
T3: inst.retransformClasses(TransformTarget.class)
T4: New call to method returns "THREE"
~~~

Example 2 proves this sequence. Two separate points stand out:

**First, installed bytecode does not change merely by removing a callback.** There is no magical `removeTransformer` behavior that undoes class modifications.

**Second, even on retransform, incapable transforms can be reapplied by the JVM.** If `I1`/`I2` instrumented a class at load time, retransforming after removing `C1`/`C2` can still preserve `I1`/`I2`'s effects. Complete uninstrumentation requires a **reversible transformation design** or deploying/restarting a fresh build, not merely removing arbitrary transformers.

Javadoc also notes that due to concurrent class loading, a transformer may still receive in-flight callbacks **after removal**. Cleaning up data structures too early can expose running callbacks to closed state. Design with reference counting/closed flags/clean handoffs and avoid memory leaks.

## 11. How can the first and second agents collide?

In real applications, you may run:
- An OpenTelemetry Java agent;
- A coverage/test agent;
- A profiler/monitor;
- An APM or framework agent;
- A native JVMTI agent alongside Java transformers.

`-javaagent` can be specified multiple times. Per the `java.lang.instrument` package specification, **`premain` is invoked in the order of the agent options on the command line**. However, when those agents register capable/incapable transformers, **transform order at class load** still follows the **four groups**, not simply `-javaagent` CLI order.

### Collision example

Agent A:
- Injects `TraceHooks.begin()` at method entry;
- Fails to ensure the loader/module can see `TraceHooks`.

Agent B:
- Injects a metric counter into the same method;
- Mistakenly rewrites the method body by keeping only original instructions while dropping Agent A's edits.

The resulting output can cause:
- Lost tracing hooks from A;
- `NoClassDefFoundError` on an invisible helper;
- Verifier errors if bytecode stacks/frames become invalid;
- Significant allocation and CPU overhead;
- Duplicate spans if both agents instrument the same library.

**There is no automatic "merge instrumentation semantics".** The JVM simply chains byte arrays sequentially. Every agent must expect input already modified by prior agents rather than assuming it always sees a pristine classfile.

### Coordination techniques

- Define **agent ordering** and capable flags explicitly in deployment.
- Define allowlists/denylists by classloader/module/package and tool scope.
- Verify **class loader visibility** of helper classes.
- Exclude exporter/logger/tracer classes themselves to prevent recursion.
- Keep transformations **idempotent** with appropriate markers/detection.
- Test fresh startup, retransform, redefine, and removal/rollback.
- Preserve instructions, exception tables, and stack maps when modifying method bodies.
- Use integrity-preserving bytecode APIs like Java 24 `ClassFile` or a maintained library for the target JDK.
- Never assume single-threaded transforms: the JVM can load many classes concurrently.

If multiple Java agents call `addTransformer(..., true)`, **registration order within the capable group** determines callback order; if one agent registers capable first and another registers incapable later, the incapable group still runs first.

## 12. Retransformation interactions when an agent modified a class at load time

### Baseline is not necessarily `.class` bytes on disk

Javadoc states retransform starts from "initial class file bytes" or the last redefinition, yet the representation may differ byte-for-byte from loaded bytes: constant pool entries/order, attributes, or method order may have been normalized by the JVM. Therefore:
- Parse with a spec-compliant classfile parser; never compute offsets manually.
- Match by **binary name + module + loader + method descriptor**, not hardcoded constant pool indices.
- Never assume a literal stays at the same byte offset across retransformations.
- Avoid caching `classfileBuffer` forever in static maps keyed by classloader; that leaks memory.

### Non-capable transformer effects are preserved

`I1`/`I2` may insert instrumentation at class load. On retransform, the JVM reapplies their effect **without calling their callbacks**, and only then invokes capable `C1`/`C2`. Updating an internal flag inside an incapable transformer at runtime **does not** automatically refresh its prior effect during retransform; design capabilities and lifecycles accordingly.

### Retransform can fail if stages become incompatible

Suppose:
- At load: `I1`/`I2` add a marker field to identify instrumentation, defining the class with that field.
- At retransform: capable `C1` emits a classfile **missing the marker field**.
- The JVM sees the new structure differs from the loaded schema; the operation can be rejected.

**Schema must remain consistent throughout the entire retransform pipeline**, even when an individual transformer thinks it is merely cleaning up another transformer's output.

## 13. Redefinition: not unlimited compile-and-swap

`redefineClasses` accepts `ClassDefinition` instances supplying replacement classfile bytes:

~~~java
ClassDefinition replacement = new ClassDefinition(
        existingClass, newClassFileBytes);
inst.redefineClasses(replacement);
~~~

Snippet inside an agent holding `Instrumentation inst` and separately **built/verified bytes**; not standalone code. The replacement classfile must share the **exact binary name** of the target and satisfy verifier/JVMTI structural restrictions. Adding a field is disallowed even if Java source recompilation succeeded.

**Key differences:**
- `redefineClasses` starts from caller-supplied replacement bytes, not merely original bytes.
- `retransformClasses` starts from initial/last-redefined bytes through the transform pipeline.
- Registered transformers can participate in define/redefine; the incapable group **still receives callbacks** on redefine.
- A class may have **active stack frames** executing old bytecodes while new method invocations run new bytes.
- Class initialization **does not re-run**, static field values do not reset, and existing instances do not "migrate schema".

**Batch atomicity:** the API specifies that if an operation fails, **no class in the batch is retransformed/redefined**. However, this is not transactional over side effects inside agent callbacks/telemetry: callbacks may have already logged, incremented counters, or triggered side effects before the JVM rejects installation. Never use side effects inside a transformer as proof that a class change committed.

### A note on modifiers

Never claim a given JVM allows changing `final` or visibility on a loaded method. JVMTI 25 imposes structural constraints on modifiers too. Check the exact version specification for method/field modifiers rather than guessing just because a classfile parses.

## 14. Active stack frames, existing instances, and JIT

When `redefineClasses` or `retransformClasses` succeeds, **a method currently executing on a stack** can continue running **old bytecodes** in its active frame while new calls execute the transformed method version. A transition window can therefore exist where both versions run concurrently.

~~~text
t0 Thread A is inside method work() version V1
t1 Agent retransforms class, installing V2
t2 Thread A continues frame work() V1
t3 Thread B calls work() anew -> V2
t4 Thread A exits V1; future calls -> V2
~~~

Consequently:
- Do not treat retransform as a barrier synchronizing concurrent semantics.
- Do not use hot bytecode transformation to change billing or authorization rules mid-flight without a rollout policy.
- Do not expect static fields to re-run initializers or instance fields to be added.
- Account for JIT deoptimization, performance spikes, and running threads.
- Measure latency/CPU/GC/tracing correctness after transformation.

When business class schemas must change, deploy a new application version. Observability agents should prefer **additive in-method-body** transformations that preserve application behavior.

## 15. Concurrency and transformer lifecycle

### Class loading can occur concurrently

A `ClassFileTransformer` can be invoked across multiple threads and class loaders. Demo `ChainAgent` uses `CopyOnWriteArrayList` for its event log and `AtomicInteger` locally; production should not log every class unboundedly due to memory/cardinality, and should use bounded buffers.

### Never reload the class being instrumented inside its callback

If transformer code:
- Invokes an HTTP exporter;
- Initializes a logging framework;
- Loads the class currently being transformed;
- Invokes reflection on the not-yet-defined class;

it can trigger class circularity/`LinkageError` or deadlock. Per `ClassFileTransformer` Javadoc, class resolution failures can be cached and surface later in hard-to-trace places.

**Inside callbacks:**
- Perform a fast scope check;
- Parse/transform with deterministic, bounded cost;
- Perform no synchronous network calls;
- Hold no long-lived global locks;
- Never log raw class bytes or sensitive method arguments;
- Offload telemetry export to runtime hooks backed by bounded queues.

### Across multiple `ClassLoader`s

The same internal name `com/example/Service` may be defined by multiple loaders. Filtering solely by name transforms both even if only one service was intended. Also inspect:
- `ClassLoader loader` and its identity/lifecycle;
- `Module module` and class domain;
- `ProtectionDomain` if policy requires;
- Binary name + method descriptor;
- Classfile/JDK version compatibility.

If a static agent cache retains strong references to `ClassLoader` and `Class<?>`, class unloading/plugin redeployment can be blocked, leaking memory. Use weak caches or explicit lifecycle cleanup.

## 16. Java 24+ Class-File API and composable transform design notes

The standard Class-File API helps you:
- Inspect typed `ClassModel` and `MethodModel`;
- Apply `ClassTransform.transformingMethodBodies(...)` to select methods;
- Apply `CodeTransform` to transform `CodeElement`s;
- Use `ClassFile.of().transformClass(...)` to build new classfile bytes.

In the demo, the callback replaces `LoadConstantInstruction` holding the target string while passing through all other elements:

~~~java
ClassFile cf = ClassFile.of();
byte[] output = cf.transformClass(cf.parse(input),
        ClassTransform.transformingMethodBodies(
                m -> m.methodName().equalsString("value"),
                (builder, element) -> {
                    if (element instanceof
                            ConstantInstruction.LoadConstantInstruction literal
                            && "BASE".equals(literal.constantValue())) {
                        builder.ldc("ONE");
                    } else {
                        builder.with(element);
                    }
                }));
~~~

This is a **snippet inside a transformer** importing Java 24 `ClassFile`, `ClassTransform`, `ConstantInstruction` with `input`. In a multi-stage chain, each stage must consume the previous stage's output rather than re-parsing an older classfile. Section 8 provides the exact runnable code.

**Production correctness** additionally requires:
- Matching methods by **descriptor**, not just name `value` (the demo has no overloads).
- Verifying constructors, `synchronized`/`native`/abstract methods, exceptions, control flow, stack maps, and debug attributes.
- Preserving invariants: leaving unrelated methods/fields untouched.
- Testing load and retransform across multiple applications, including already-loaded classes.
- Verifying `ClassFile` API/bytecode target against the application's JDK version.
- When using third-party ASM/Byte Buddy on Java 17/21, testing with newer classfile versions and other framework agents.

The Class-File API is not a license to bypass JVMTI limits. `ClassFile` can build a classfile with an added field (valid at initial load); **JVMTI can still reject it** if you attempt to hot-swap an already-loaded class.

## 17. Testing strategy: standalone, chained, retransform, redefine, and rollback

### A practical test matrix

| Case | Expected outcome |
| --- | --- |
| Startup `-javaagent` | `premain` runs before app `main` |
| JAR missing `Premain-Class` | Startup fails with manifest error |
| Observation-only agent returns `null` | Class behavior preserved |
| `addTransformer(..., false)` | Callback on load/redefine; skipped on retransform |
| `addTransformer(..., true)` | Callback on load/redefine/retransform when supported |
| Register capable before incapable | At load, incapable still runs before capable |
| Two incapables | Registration order within group |
| Two capables | Registration order within group |
| Java vs. native transformers | Four Javadoc groups (requires separate JVMTI fixture) |
| `I1`: `BASE`→`ONE` | Stage 1 receives original bytes |
| `I2`: `ONE`→`TWO` | Stage 2 sees `I1` output |
| `C1`: `TWO`→`THREE` | Stage 3 sees `I2` output |
| `C2`: `THREE`→`FOUR` | Stage 4 sees `C1` output |
| Method output after load | `FOUR` |
| Retransform method | `FOUR`, only `C1`/`C2` callbacks |
| `I1`/`I2` on retransform | No callbacks; effects reused |
| Remove `C2` | Current class bytes stay `FOUR` |
| Retransform after removing `C2` | Method now returns `THREE` |
| Capability `false` | Do not call retransform/redefine |
| Target class unmodifiable | Do not attempt edit; report unsupported |
| Valid body-only redefine | Applies per contract |
| Valid body-only retransform | Applies per contract |
| Add instance field to loaded class | Rejected |
| Add static field to loaded class | Rejected |
| Add method to loaded class | Rejected |
| Change method signature | Rejected |
| Change superclass/interface hierarchy | Rejected |
| Change `NestHost`/`NestMembers`/`Record`/`PermittedSubclasses` | Rejected per JVMTI 25 |
| Change class name to another name | JVM rejects |
| Corrupt replacement bytes | JVM rejects without partial install |
| Redefine batch with one invalid class | No partial batch installed |
| Existing instance after failed structural redefinition | Retains old fields/behavior |
| Existing instance after body-only retransform | Same schema; new body runs on new calls |
| Active stack frames during transform | May continue old bytecodes |
| In-flight callbacks during `removeTransformer` | Do not assume callbacks stopped immediately |
| Register same transformer object repeatedly | Manage registrations; avoid doing this |
| Transformer throws exception | Downstream transformers still run per Javadoc |
| Invalid bytes from mid-chain transformer | JVM verification/redefine fails |
| Different `ClassLoader`s with same internal name | Do not mis-instrument |
| Agent + profiler + OTel in same JVM | Valid output, no duplicate hooks |
| Runtime with virtual threads | Runtime hooks and context propagation still accurate |
| Async telemetry exporter temporarily down | Does not block class-loading threads indefinitely |
| Restricted module access | Do not open packages overly broadly |
| Agent shutdown/restart | No leaked `ClassLoader`s/exporters/caches |
| Performance overhead | Within CPU/GC/p95/p99 budgets |

**Never rely solely on exit code 0.** A transformer throwing an exception can be treated like `null` so the app still runs. Verify **class method behavior** and the **callback chain** together. For structural failures, assert both the exception **and** that reflection/class behavior remained unchanged.

### Cautious rollout

- Run integration tests on target JDK versions and providers;
- Pin agent versions/checksums;
- Test framework/classloader interactions, especially generated/proxy classes;
- Measure startup time, code cache, heap, allocations, GC, and request latency;
- Canary on a small instance group;
- Maintain a kill switch/feature flag for telemetry hooks, without treating `removeTransformer` as full rollback;
- Keep **restart rollback with the appropriate artifact/flags** ready.

## 18. Common errors and fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Callback order differs from `addTransformer` order | Four-group priority | Read `ClassFileTransformer` Javadoc |
| Incapable callback not called again | Retransform reuses prior result | Expected per contract, not a bug |
| Returning `null` leaves class unchanged | `null` means no transformation | Return valid bytes if intending to modify |
| Repeated callbacks duplicate metrics/hooks | Non-idempotent transform | Marker/version guard, regression tests |
| Removed transformer yet method stays instrumented | Installed bytes do not auto-revert | Controlled retransform or restart |
| Removing repeatedly added instance removes only one | Removes most recent matching registration | One instance per registration |
| Transform overwrites prior agent's output | Breaks composability | Transform current input, pass through elements |
| Trying to add field on retransform | JVM schema restrictions | Move state to external map/helper or redeploy |
| Trying to add method on redefine | Method schema change | Do not hot-swap; build/redeploy |
| Class redefinition fails with `VerifyError` | Invalid stack map/bytecode | Standard parser/builder and tests |
| Classfile version too new | JVM does not support target | Build with matching `--release` and runtime |
| Class name mismatch | Replacement bytes have wrong binary name | Compile with exact same binary name |
| `isModifiableClass` `true` yet redefine fails | Invalid structural change | Check schema restrictions |
| `isRetransformClassesSupported` `false` | Manifest/runtime lacks capability | Check requirements and provider |
| `ClassFormatError` | Invalid bytes | Do not patch raw class bytes |
| `NoClassDefFoundError` after instrumentation | Agent helper invisible | Check loader/module/bootstrap helpers |
| `LinkageError` in transformer | Recursive class loading or duplicate definitions | Scope filtering and avoid side effects |
| Updated loaded class yet old object "lacks new field" | JVM rejected schema; does not migrate objects | New deployment/data migration |
| New method effect missing in active frame | Old frame may finish old bytecodes | Wait for boundary/rollout policy |
| Class stays old after removing flag without restart | JVM still runs old installed bytes | Restart per deployment |
| Instrumentation test passes alone, fails with OTel | Transform order/loader/proxy conflict | Multi-agent integration matrix |
| Static cache retains old classloaders | Strong references | Weak/lifecycle-aware cache |
| Transform callback makes HTTP calls | Blocking/recursion at class load | Bounded runtime telemetry queue |
| Agent logs source bytes | Risks leaking implementation/secrets | Minimal logs and redaction policy |
| Native transformer behaves differently from Java | Distinct native JVMTI grouping and ordering | Test separately if native agent exists |
| Live attach restricted | JEP 451 / integrity policy | Prefer approved startup agent |
| Java 17 cannot find `java.lang.classfile` | Standard API from Java 24 | Pick compatible library or JDK 24+ |
| Compiler reports duplicate class | Compiled original and alternate into same folder | Compile into separate outputs |
| Alternate target accidentally on classpath | JVM loads wrong version initially | Keep variant off classpath; read bytes only |

## 19. Safe design rules when multiple tools instrument together

A production observability pipeline should uphold these invariants:

**Classfile validity:** every stage returns a well-formed classfile. If unchanged, return `null`. Never mutate input buffers; never copy offsets/constant-pool entries via string slicing.

**Class schema integrity:** during retransform/redefine, stages alter only method code while preserving field/method names, descriptors, inheritance, nest/record/sealed metadata, and class identity. Violations fail installation.

**Composability:** stage B always accepts bytes produced after stage A, even if A injected hooks. Never silently rebase onto the `.class` file on disk and wipe out A's work.

**Controlled repeatability:** capable transformers may run multiple times. Never duplicate probes, equate callback counts to request throughput, or bloat classfile size unboundedly.

**Recoverability:** removing a transformer only stops future callbacks (in-flight ones may remain) without undoing old bytes. Rollback requires knowing chain order, holding valid baseline classfiles, or restarting safely.

**Do not abuse agent privileges:** JAR/Attach/Module Opens run with the JVM process's privileges; use only approved agents, least-privilege configs, provenance checks, dependency scanning, and controlled telemetry egress. Never treat instrumentation as a way to bypass security boundaries.

**Instrument only what is needed:** never parse and instrument every JDK class when targeting a few framework classes. Scope filters, sampling, and bounded queues curb startup and latency overhead.

## 20. Self-check questions

1. **When is `ClassFileTransformer` called?** Class define/load, redefine, and if capable, retransform.
2. **What does returning `null` do?** Preserves current bytes without discarding the class.
3. **What does returning `byte[]` do?** Passes new bytes down the transformer chain.
4. **Can `classfileBuffer` be mutated directly?** No.
5. **How many transformer order groups are in the Javadoc?** Four.
6. **Between incapable Java and capable Java, which runs first at load?** Incapable.
7. **Within a group, what determines order?** Registration order.
8. **If registered `C1, I1, C2, I2`, what is load-time order?** `I1, I2, C1, C2`.
9. **On retransform, do `I1`/`I2` receive callbacks?** No, if incapable.
10. **Where do `I1`/`I2`'s effects go during retransform?** The JVM reapplies their prior results.
11. **Which bytes do `C1`/`C2` receive?** Output from preceding stages.
12. **If `C2` is removed, does the method change immediately?** No.
13. **On retransform after removing `C2` in the demo, what does the method return?** `THREE`.
14. **In the demo, before removing `C2`, what did the method return?** `FOUR`.
15. **Can you add a field via retransform on a loaded class?** No, per JVMTI 25.
16. **Can you add a method via redefine on a running class?** No, per JVMTI 25.
17. **Can you edit a method body?** Yes, if bytes/schema remain valid.
18. **Can you change the superclass?** No.
19. **Can you change a method descriptor?** No.
20. **Can you change `NestHost`/`NestMembers`?** No.
21. **Can you change a `Record` attribute during hot redefine?** No.
22. **Can you change `PermittedSubclasses`?** No.
23. **Can initial class load add a field?** Yes, if the final classfile is valid.
24. **Does `isModifiableClass == true` guarantee any schema change works?** No.
25. **Where is `Can-Retransform-Classes` requested?** In the agent JAR manifest.
26. **Where is `Can-Redefine-Classes` requested?** In the corresponding manifest.
27. **What input does `redefineClasses` take?** `ClassDefinition` with replacement bytes.
28. **Which bytes does `retransformClasses` start from?** Initial/last-redefined representation, where the JVM may alter constant pool layout.
29. **Does a failed retransform batch partially install?** Per API, no.
30. **Could callbacks before failure already have caused side effects?** Yes.
31. **Do static fields automatically re-run initializers?** No.
32. **Do existing objects automatically gain new fields?** No.
33. **Can active stack frames continue running old code?** Yes.
34. **Should the same transformer instance be registered multiple times?** No.
35. **Which registration does `removeTransformer` remove if duplicated?** Most recently added matching one.
36. **Does an exception in a transformer stop the chain?** No; per Javadoc, execution continues as if `null` was returned.
37. **Can the verifier reject chain output even when callbacks threw no exceptions?** Yes.
38. **Since which Java version is the `ClassFile` API stable?** Java 24.
39. **Did the Java 17 runnable example use external libraries?** No.
40. **What did the Java 24 demo use to edit the constant?** `ClassFile`/`ClassTransform`/`CodeTransform` and `ldc`.
41. **Are native JVMTI transformers in the same group as Java ones?** There are two separate native groups among the four groups.
42. **Is `premain` order across multiple `-javaagent` flags identical to transformation groups?** Not entirely.
43. **Should bootstrap classes be instrumented indiscriminately?** No.
44. **Can an agent be used to bypass module access permissions arbitrarily?** Never do so.
45. **What is needed to instrument same-named classes in different class loaders?** Check loader/module and origin.
46. **Should observability tools log raw class bytes?** Generally no; they are sensitive.
47. **Can all instrumentation be rolled back with `removeTransformer`?** No.
48. **What should you do when the data model must change?** Build/redeploy and run data migration.
49. **Can agents modifying the same method collide?** Yes; integration testing is mandatory.
50. **Safest way to update instrumentation in production?** Canary, verified agent, scoped transforms, performance tests, and deployment/restart rollback.

## 21. Current official documentation

- [Java SE 25 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): group order, transform chaining, incapable/capable behavior, exception semantics.
- [Java SE 25 — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): `add`/`removeTransformer`, capability checks, retransform/redefine contract, atomicity, active frames.
- [Java SE 25 — java.lang.instrument package](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html): startup agents, multi-agent manifests, `premain`, and security responsibilities.
- [Java SE 25 — ClassDefinition](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): class object and replacement bytes.
- [Java SE 25 — UnmodifiableClassException](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/UnmodifiableClassException.html): unmodifiable class.
- [Java SE 25 — JVMTI Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html): `RedefineClasses`/`RetransformClasses`, schema restrictions, and structural changes.
- [Java SE 25 — ClassFile](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html): type-safe parse/transform/serialize.
- [Java SE 25 — ClassTransform](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassTransform.html): `transformingMethodBodies` filter/predicate.
- [Java SE 25 — CodeTransform](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/CodeTransform.html): code element processing and transform composition.
- [Java SE 25 — ConstantInstruction.LoadConstantInstruction](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/instruction/ConstantInstruction.LoadConstantInstruction.html): loading constants in method bytecode.
- [OpenJDK — JEP 484 Class-File API](https://openjdk.org/jeps/484): standard API from Java 24.
- [OpenJDK — JEP 451 Dynamic Agent Loading](https://openjdk.org/jeps/451): integrity by default and dynamic attach permissions.
- [OpenTelemetry — Java zero-code instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/): ecosystem example using transformation for real-world observability.

**Conclusion:** `ClassFileTransformer` uses **four-group ordering**, passing bytes from each transformer to the next. During `retransformClasses`, **retransformation-incapable** transformers **do not receive callbacks**, yet their prior load/redefine effects are reused by the JVM. Both `redefineClasses` and `retransformClasses` enforce **class structure limits**: no adding/removing/renaming fields or methods, no changing inheritance, and restricted metadata stays fixed, even though method body edits can be valid. Removing a transformer **does not automatically restore old bytes**. Consequently, modern observability agents must emphasize bytecode correctness, composability, idempotency, capability checks, classloader isolation, performance, security, and controlled deployment rollback.
