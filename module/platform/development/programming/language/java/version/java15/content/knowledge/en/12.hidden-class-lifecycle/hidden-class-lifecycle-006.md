# Limits of Instrumentation, Redefine, and Retransform for Hidden Classes in Java

> **Context:** This lesson belongs to the **Hidden Class Lifecycle** group of the Java 15 module. Hidden classes were standardized in **Java 15** and remain in modern JDKs (Java 17, 21, 25…). This lesson explains precisely what Java agents and the JVM Tool Interface (JVM TI) **can observe**, what they **cannot modify** after a hidden class has been defined, and valid design alternatives. All examples use stable APIs on **JDK 17+**, without using deprecated class-generation mechanisms or preview features.

## 1. Key takeaway first

A hidden class can be created via:

```java
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(bytes, true);
Class<?> hidden = hiddenLookup.lookupClass();
```

This is a **snippet**, assuming `bytes` is a valid classfile belonging to the same runtime package as the lookup class, and called where the lookup has sufficient privileges. This is not a standalone program; the complete program is in section 6.

A hidden class is a real JVM class, yet **has no ordinary binary name for other classes to link against or for a class loader to find by name**. Under the official instrumentation APIs:

- `hidden.isHidden()` returns `true`.
- `Instrumentation.isModifiableClass(hidden)` returns `false`: a hidden class is **not a valid target** for redefinition or retransformation by a Java agent.
- `Instrumentation.retransformClasses(hidden)` **cannot be used to modify** an already-defined hidden class.
- `Instrumentation.redefineClasses(new ClassDefinition(hidden, ...))` also **cannot be used to replace the definition** of a hidden class.
- This **does not mean a hidden class is invisible**: it can appear in `Instrumentation.getAllLoadedClasses()`, be accessed via `Class<?>`, reflection, method handles, and appropriately capable diagnostic tools.
- If you actively **transform classfile bytes before calling** `defineHiddenClass`, you are controlling the **input to a new definition**, **not** redefining/retransforming an existing hidden class.

**Three things often confused are:** (1) observing a loaded class, (2) intervening in bytecode while **defining** a class, and (3) **modifying** an existing class definition. Hidden classes strictly restrict the third, without making the first two impossible in every context.

## 2. Four terms: instrumentation, transformation, retransformation, redefinition

| Term | Goal | Typical timing | Java tooling |
| --- | --- | --- | --- |
| **Instrumentation** | Gathering information or adding monitoring, testing, coverage, profiling logic… | Before and/or during program execution | Agents using `java.lang.instrument`, JVM TI; sometimes other tools |
| **Class-file transformation** | Transforming input bytecode of a **class definition** | Before the JVM completes defining the class | `ClassFileTransformer.transform(...)` for corresponding definition flows; or the framework transforming bytes before `defineHiddenClass` |
| **Retransformation** | Re-running the transformation pipeline on an **already-loaded** class | After initial definition | `Instrumentation.retransformClasses(Class<?>...)` |
| **Redefinition** | Providing replacement classfile bytes for an **already-loaded** class | After initial definition | `Instrumentation.redefineClasses(ClassDefinition...)` |

`Instrumentation` is the interface used inside a **Java agent**, distinct from an arbitrary ability to modify every class in the JVM. `ClassFileTransformer` defines a callback that can be registered with `addTransformer(...)`. Agent permissions and behavior depend on JVM capabilities, registration timing, class kind, and API rules.

### How do the two methods for modifying loaded classes differ?

**Retransform**:

```java
void retransformClasses(Class<?>... classes)
        throws UnmodifiableClassException;
```

- Uses the transformation pipeline to produce a new version of an existing class.
- Transformers registered with `canRetransform=true` can be invoked again during this process.
- Requires both **JVM/agent retransformation support** and **a modifiable class**.
- Not a way to create a brand-new `Class<?>` with a different identity.

**Redefine**:

```java
void redefineClasses(ClassDefinition... definitions)
        throws ClassNotFoundException, UnmodifiableClassException;
```

- Passes target classes and **replacement classfile bytes** via `ClassDefinition`.
- Requires JVM/agent redefinition support and modifiable target classes.
- Used when updating method bodies of existing classes while satisfying compatibility constraints.
- **Does not** allow arbitrary structural changes; for ordinary classes, JVM rules still restrict adding/removing/renaming fields or methods, changing signatures, inheritance hierarchies, and certain classfile attributes.

**Common point for hidden classes:** neither operation is a valid way to modify an already-defined hidden class. Global JVM support for **the feature** does not make a specific hidden class modifiable.

## 3. What is a hidden class and why does this restriction exist?

A hidden class is defined via `MethodHandles.Lookup.defineHiddenClass(...)`, bypassing the ordinary class-loading process with a binary name. The JVM may assign it a runtime name with a distinct suffix, yet that name is **not a binary name discoverable by `Class.forName`**.

For example, a run might produce a name shaped like:

```text
HiddenTarget/0x0000000800c01234
```

This is **only an illustrative form**. Do not hard-code the suffix: it is JVM-generated and can vary across runs.

Consequences:

1. `hidden.getName()` can print a runtime name; **having a display name** does not mean **having a binary name for re-lookup**.
2. `Class.forName(hidden.getName())` is not a mechanism for finding hidden classes.
3. Frameworks must retain the `Class<?>` or `MethodHandles.Lookup` returned from `defineHiddenClass`, or appropriate direct references, to continue operating on it.
4. Hidden classes can be short-lived and **unloaded independently** of their defining class loader when `STRONG` is not selected, depending on remaining references and the garbage collector.
5. Agents cannot rely on "finding the class by name and patching its bytecode" as with an ordinary class.

Current JDK `MethodHandles.Lookup` documentation explicitly states that hidden classes cannot be modified by **Java agents** or **tool agents via JVM TI**. This is a design property, **not a bug caused by a missing JVM flag**.

### Differences unrelated to modifiability

- `NESTMATE` allows a hidden class to join the lookup class's nest for appropriate `private` access. It does **not** allow redefining/retransforming the hidden class.
- `STRONG` changes the lifecycle relationship with the class loader. It does **not** make a hidden class modifiable.
- A hidden class can have methods/fields/constructors and execute bytecode. It is **not** an uncallable mock object.
- A hidden class is not synonymous with an **anonymous class** declared via `new Interface() { ... }`. Classify with `Class.isHidden()`, rather than inferring from `$` in names or `isAnonymousClass()`.
- Having a `Lookup` with strong privileges **does not make** `Instrumentation.isModifiableClass(hidden)` become `true`. Those are two separate capability groups.

## 4. Three `Instrumentation` checks and decision order

Official APIs in `java.lang.instrument.Instrumentation`:

```java
boolean isModifiableClass(Class<?> theClass)
boolean isRetransformClassesSupported()
boolean isRedefineClassesSupported()
```

Distinguish carefully:

- `isModifiableClass(clazz)`: can this **specific class** be **redefined/retransformed**?
- `isRetransformClassesSupported()`: do the **JVM and agent configuration** support retransformation?
- `isRedefineClassesSupported()`: do the **JVM and agent configuration** support redefinition?

An ordinary class may be marked modifiable while the agent lacks retransform/redefine capabilities. Conversely, an agent possessing both capabilities still cannot modify a hidden class.

Check order before calling:

```java
if (!inst.isRetransformClassesSupported()) {
    // No retransform capability in the current JVM/agent.
} else if (!inst.isModifiableClass(target)) {
    // Target class is not permitted to be retransformed.
} else {
    // Candidate to attempt retransform;
    // still handle other valid errors.
}
```

This is a **snippet** with `inst` and `target` already present inside a method, not a standalone program.

Specifically for a hidden class:

```java
boolean hiddenClass = target.isHidden();
boolean modifiable = inst.isModifiableClass(target);
```

If `hiddenClass` is `true`, then `modifiable` is `false` due to hidden class restrictions. Therefore, **do not confuse the agent's two capability flags with the per-class modifiability check**.

### When a call fails, identify the exact cause

| Situation | Relevant result/exception | Interpretation |
| --- | --- | --- |
| Target class is unmodifiable, e.g., a hidden class | `isModifiableClass=false`; `retransformClasses`/`redefineClasses` may throw `UnmodifiableClassException` | Limitation of the **specific class** |
| JVM/agent does not support the requested feature | `isRetransformClassesSupported=false` or `isRedefineClassesSupported=false`; call may throw `UnsupportedOperationException` | Limitation of **agent capability/configuration** |
| Redefining an ordinary class with disallowed structural changes | May throw `UnsupportedOperationException` | Attempted an update beyond redefinition limits |
| Replacement classfile is invalid | May raise `ClassFormatError`, `VerifyError`, or appropriate linkage errors | **Input bytecode** error, not a mechanism granting hidden class modification |
| `null` passed as target class | `NullPointerException` per API | Argument error |
| Method parameters or signature mismatch when using method handles | Corresponding method-handle lookup/call error | Separate issue from modifiability |

**Do not draw a blanket conclusion from a single exception:** a call can be rejected **earlier** due to missing capability, and a hidden class remains unmodifiable even when capability is present.

## 5. How to obtain `Instrumentation`: a Java agent started with `premain`

`Instrumentation` is not a utility you can arbitrarily instantiate via `new Instrumentation()`. The JVM passes this object to an agent via a valid entry point, typically `premain` when started with `-javaagent`.

Notes:

- In the agent JAR's manifest file, `Premain-Class` points to the class containing `premain`.
- The `Can-Retransform-Classes: true` and `Can-Redefine-Classes: true` attributes request the corresponding capabilities **if supported by the JVM**.
- Enabling manifest capabilities **does not** bypass a hidden class's unmodifiability restriction.
- Agents can be launched via other mechanisms at different times, though permission policies, support, and JDK warnings may differ. This lesson uses **startup with `-javaagent`** for reproducible results.
- Do not add `--add-opens` or module-opening flags hoping to make hidden classes modifiable; that is not what those flags do.

The hands-on example in the next section uses two Java files and one manifest; no external libraries are required.

## 6. Complete Java program: proving the restriction on a hidden class

The program was verified by compiling and running on **OpenJDK 21**. It uses syntax/APIs available on **Java 17+**. For Java 17 compatibility when compiling with a newer JDK, use `javac --release 17`.

We create an ordinary class `HiddenTarget` as a **bytecode template**, then define a separate hidden class from that exact classfile. The agent receives `Instrumentation` to inspect the hidden class's `Class<?>` object.

### 6.1. File `HiddenModAgent.java`

```java
import java.lang.instrument.Instrumentation;

public final class HiddenModAgent {
    private static volatile Instrumentation inst;

    public static void premain(String arguments,
                               Instrumentation instrumentation) {
        inst = instrumentation;
    }

    public static Instrumentation getInstrumentation() {
        if (inst == null) {
            throw new IllegalStateException(
                    "Start with -javaagent:hidden-mod-agent.jar");
        }
        return inst;
    }
}
```

The agent stores the `Instrumentation` object in a `volatile` field once the JVM calls `premain`. In this example there is no transformer; the goal is to **verify the restrictions**, not modify any class.

### 6.2. File `HiddenModDemo.java`

```java
import java.io.InputStream;
import java.lang.instrument.ClassDefinition;
import java.lang.instrument.Instrumentation;
import java.lang.instrument.UnmodifiableClassException;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Arrays;

public class HiddenModDemo {
    public static void main(String[] args) throws Throwable {
        Instrumentation inst = HiddenModAgent.getInstrumentation();

        // Read the classfile of an ordinary class as input bytes.
        byte[] bytes;
        try (InputStream in = HiddenModDemo.class
                .getResourceAsStream("HiddenTarget.class")) {
            if (in == null) {
                throw new IllegalStateException(
                        "Missing HiddenTarget.class");
            }
            bytes = in.readAllBytes();
        }

        Class<?> normal = HiddenTarget.class;

        // From these bytes, create a DIFFERENT class that is hidden.
        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(bytes, true);
        Class<?> hidden = hiddenLookup.lookupClass();

        System.out.println("normal.hidden=" + normal.isHidden());
        System.out.println("hidden.hidden=" + hidden.isHidden());
        System.out.println("hidden.modifiable="
                + inst.isModifiableClass(hidden));

        // Hidden classes are still observable via the loaded class list.
        System.out.println("hidden.inAllLoaded="
                + Arrays.asList(inst.getAllLoadedClasses())
                        .contains(hidden));

        // However, they have no name for a class loader to initiate/find by binary name.
        System.out.println("hidden.inInitiated="
                + Arrays.asList(inst.getInitiatedClasses(
                        hidden.getClassLoader())).contains(hidden));

        boolean notFound;
        try {
            Class.forName(hidden.getName(),
                    false, hidden.getClassLoader());
            notFound = false;
        } catch (ClassNotFoundException ex) {
            notFound = true;
        }
        System.out.println("hidden.nameLookupFails=" + notFound);

        // Cannot be modified by an agent, yet its methods can still be invoked.
        MethodHandle mh = hiddenLookup.findStatic(
                hidden, "answer",
                MethodType.methodType(String.class));
        String answer = (String) mh.invokeExact();
        System.out.println("hidden.answer=" + answer);

        // Request retransform; rejected because the class is unmodifiable
        // or because the capability is unavailable on the JVM/agent.
        boolean retransformRejected;
        try {
            inst.retransformClasses(hidden);
            retransformRejected = false;
        } catch (UnmodifiableClassException
                 | UnsupportedOperationException ex) {
            retransformRejected = true;
        }
        System.out.println("retransform.rejected="
                + retransformRejected);

        // Redefinition is also disallowed on hidden classes.
        boolean redefineRejected;
        try {
            inst.redefineClasses(
                    new ClassDefinition(hidden, bytes));
            redefineRejected = false;
        } catch (UnmodifiableClassException
                 | UnsupportedOperationException ex) {
            redefineRejected = true;
        }
        System.out.println("redefine.rejected=" + redefineRejected);
    }
}

// Same package, compiled by javac into HiddenTarget.class.
// This class is ORDINARY; it does not automatically become hidden.
class HiddenTarget {
    static String answer() {
        return "OK";
    }
}
```

The file `HiddenModDemo.java` contains **two top-level classes**: public `HiddenModDemo` and package-private `HiddenTarget`. `javac` generates two corresponding class files from the same source file; do not put `HiddenTarget` into a third Java file on your own.

### 6.3. File `MANIFEST.MF`

```text
Manifest-Version: 1.0
Premain-Class: HiddenModAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true
```

This is the manifest content: save it as a text file with normal line endings, preferably with a trailing blank line. The manifest requests the appropriate capabilities from the JVM; actual support is still determined by `Instrumentation`'s `is...Supported()` methods.

### 6.4. Compile, package agent, and run commands

Open a terminal in the directory containing the two `.java` files and `MANIFEST.MF`. The following commands use `javac`, `jar`, and `java` from JDK 17+:

```bash
javac --release 17 -encoding UTF-8 HiddenModAgent.java HiddenModDemo.java

jar --create --file hidden-mod-agent.jar \
    --manifest MANIFEST.MF HiddenModAgent.class

java -javaagent:hidden-mod-agent.jar HiddenModDemo
```

The trailing `\` in the `jar` command is a **line-continuation symbol for Bash-like shells**. If using PowerShell or Command Prompt on Windows, run the `jar` command on **one line**:

```text
jar --create --file hidden-mod-agent.jar --manifest MANIFEST.MF HiddenModAgent.class
```

`HiddenModDemo.class` and `HiddenTarget.class` reside on the application classpath, while `HiddenModAgent.class` is packaged into the agent JAR. There is no need to include the entire application inside the agent JAR.

### 6.5. Exact stdout

On JDK 17+ supporting standard Java agents, running the code above outputs:

```text
normal.hidden=false
hidden.hidden=true
hidden.modifiable=false
hidden.inAllLoaded=true
hidden.inInitiated=false
hidden.nameLookupFails=true
hidden.answer=OK
retransform.rejected=true
redefine.rejected=true
```

This output was verified by an execution on OpenJDK 21. On a JVM with restricted capabilities, the **retransform/redefine rejected** result remains accurate, though the specific exception may be `UnsupportedOperationException` instead of `UnmodifiableClassException`. Hence the code catches both types and prints a rejection flag.

**Do not** write tests requiring exact **exception message text** or hidden class name suffixes; such details may be implementation-dependent.

## 7. Complete explanation of each output line

### 7.1. `normal.hidden=false` and `hidden.hidden=true`

`HiddenTarget.class` is an ordinary class loaded by the class loader by name. `hidden` is a separate class created via `Lookup.defineHiddenClass` from `HiddenTarget.class` bytes. **Identical classfile bytes do not mean identical class identity.**

Therefore:

```java
boolean sameClass = normal == hidden; // false
```

This is an illustrative snippet using the two variables from the main program. Do not assume modifying or reloading `HiddenTarget.class` normally will update any hidden classes previously created from older bytes.

### 7.2. `hidden.modifiable=false`

This is direct evidence from the Java agent:

```java
inst.isModifiableClass(hidden)
```

The value `false` indicates the hidden class is not a valid target for either dynamic update group. There is no `redefineHiddenClass` overload on `Instrumentation` to bypass this limit.

This is also why you should **check modifiability before calling class-modification APIs**, instead of trying and assuming every class in `getAllLoadedClasses()` is modifiable.

### 7.3. `hidden.inAllLoaded=true`

`Instrumentation.getAllLoadedClasses()` returns a snapshot of classes currently loaded by the JVM, **including hidden classes/interfaces**. In the example, the strong reference `Class<?> hidden` is still alive, so that hidden class appears in the snapshot.

This addresses a common misconception: **unredefinable does not mean invisible**.

### 7.4. `hidden.inInitiated=false`

`Instrumentation.getInitiatedClasses(loader)` has different semantics: it lists classes that the loader can **find by name**, involving corresponding name loading and linkage mechanisms. This API **does not list hidden classes/interfaces** or arrays whose element type is a hidden class.

Therefore, `getAllLoadedClasses()` and `getInitiatedClasses(...)` **are not interchangeable** when reporting on hidden classes.

### 7.5. `hidden.nameLookupFails=true`

`Class.forName(hidden.getName(), false, hidden.getClassLoader())` cannot locate the hidden class by its runtime name. Do not design registries or debuggers that rely on the `getName()` string to re-find a hidden class.

Instead, store the `Class<?>` or `Lookup` returned right upon definition; for observation tools, use appropriate enumeration APIs.

### 7.6. `hidden.answer=OK`

Even though unmodifiable, the hidden class still has an executable `answer()` method. `hiddenLookup.findStatic(...)` creates a method handle from the appropriate lookup, and `invokeExact()` invokes it successfully.

**Do not confuse "cannot modify the definition" with "cannot execute / cannot reflect."** Those are two independent properties.

### 7.7. `retransform.rejected=true`

The agent attempted to call:

```java
inst.retransformClasses(hidden);
```

However, the hidden class is unmodifiable. If the operation is rejected because of the class itself, the API uses `UnmodifiableClassException`; if retransformation capability is missing, `UnsupportedOperationException` is also possible.

The program catches both types to demonstrate **there is no valid update path** for hidden classes, not to conflate the causes. In production applications, log the exact exception type and capability status to aid diagnostics.

### 7.8. `redefine.rejected=true`

The agent also attempted:

```java
inst.redefineClasses(new ClassDefinition(hidden, bytes));
```

`ClassDefinition` holds the target class and the replacement bytes to apply. Even though the bytes come from the valid `HiddenTarget` classfile, **the target class is still an unmodifiable hidden class**.

If redefinition capability is available, the call is rejected because the class is unmodifiable; if capability is missing, it may be rejected earlier at the agent/JVM configuration level. **Do not treat replacing bytes with identical bytes or enabling `NESTMATE`/`STRONG` as ways to make redefinition valid.**

## 8. Transforming bytecode before `defineHiddenClass` is not retransformation

A valid strategy for a framework that **generates hidden classes itself** is to control bytecode **before the JVM defines it**:

```text
Source code / template class / bytecode generator
                |
                v
          original byte[]
                |
                v
  Generate/transform bytecode as needed
       (before defining the class)
                |
                v
  Lookup.defineHiddenClass(transformedBytes, ...)
                |
                v
     created Class<?> hidden
                |
                +--> use / observe / invoke methods
                |
                +--> DO NOT redefine/retransform this class
```

Pseudo-code example (not a standalone runnable program because `transformBytecode` is a framework-specific API):

```java
byte[] original = readTemplateClassFile();
byte[] transformed = transformBytecode(original);
MethodHandles.Lookup created =
        MethodHandles.lookup().defineHiddenClass(
                transformed, true);
Class<?> generatedClass = created.lookupClass();
```

**Correctness:** After transformation, the bytes must still form a **valid JVM class file**, have a compatible package, and satisfy lookup requirements. `defineHiddenClass` can throw `ClassFormatError`, `VerifyError`, `IllegalAccessException`, or corresponding errors if data or privileges are invalid.

This is **creating a new hidden class from engineered bytes**, not modifying an old hidden class. You cannot take an old `Class<?>` and ask the JVM to "swap the code inside that exact same class" via `defineHiddenClass`.

### Updating dynamically generated code after a class has been created

When business requirements change logic, one design approach is:

1. Keep the **template or original logic model** controlled by the application.
2. Generate/transform **new bytes** according to the new version of the logic.
3. Call `defineHiddenClass(...)` to create **a new hidden class**, receiving a new `Class<?>`/`Lookup`/`MethodHandle`.
4. Update an **application-controlled dispatch point**, such as a registry, factory, service, or method handle reference, so new tasks use the new version.
5. Manage the lifecycle of old references according to concurrency and resource-safety requirements.

**Limitation:** existing references holding instances/method handles of the old hidden class **do not automatically switch** to the new hidden class. They retain their old class identity and behavior. Do not describe this as "hot-swapping the same class"; in reality, it is **creating and selecting a new class**.

## 9. Scope of `ClassFileTransformer`: do not equate with post-definition modification

`ClassFileTransformer` is the official API for agents to transform classfiles at calls/triggers defined by the API. For **ordinary classes**, an agent can:

- Register a transformer before a class is defined to transform its initial bytecode.
- Use `retransformClasses(...)` to rerun transformation if capability exists and the class is modifiable.
- Use `redefineClasses(...)` to supply a new classfile to a modifiable class, subject to redefinition constraints.

For **hidden classes**, make a further distinction:

- Being **observed** in the loaded-class list or having a tool inspect bytecode information **does not grant permission to modify** that class via a Java agent.
- You cannot use `retransformClasses(hidden)`/`redefineClasses(hidden)` as an update lifecycle for hidden classes.
- Do not write tooling assuming `ClassFileTransformer.transform(...)` will provide a mechanism to patch **every hidden class** after it appears. Transformation callbacks and loaded-class update APIs have **different preconditions**.
- If the framework itself owns the bytes fed into `defineHiddenClass`, **placing transformation logic in the byte generation/preparation stage** is clear and controllable.
- Do not assert that every JVM, framework, or agent will fire the exact same set of callbacks for every kind of class. To know which events a specific tool observes, consult the contract and test on your target JDK/JVM.

### How to configure `addTransformer` for ordinary classes (illustrative)

```java
inst.addTransformer(transformer, true);
```

This line is a **snippet** requiring `Instrumentation inst`, a suitable `ClassFileTransformer transformer`, and retransformation capability. The `true` argument **only** requests that the transformer be able to participate in retransformation; it **does not turn hidden classes into modifiable classes**.

A transformer can return `null` when it makes no changes to a classfile; this differs from calling `retransformClasses(...)` and receiving an exception.

## 10. Java agents and JVM TI: observation differs from modification

Do not equate these two statements:

- "A tool can **list or observe** a hidden class."
- "A tool can **replace the definition** of a hidden class."

JVM TI provides many APIs for profilers, debuggers, and JVM-level agents. Certain information can be read or observed depending on capabilities and implementation. However, hidden classes are not modifiable via **RedefineClasses**/**RetransformClasses** under the corresponding mechanisms.

For Java agents (`java.lang.instrument`):

| Need | Possible with a hidden class? | API / hint |
| --- | --- | --- |
| Know whether a `Class<?>` is hidden | **Yes** | `clazz.isHidden()` |
| List loaded classes, including hidden ones | **Yes** | `Instrumentation.getAllLoadedClasses()` |
| List hidden classes via initiated class loader | **No** | `getInitiatedClasses(loader)` intentionally excludes hidden classes |
| Look up a hidden class by name | **No** | `Class.forName(hidden.getName())` cannot find it |
| Access valid class/method info | **Yes, per privileges** | Reflection, `MethodHandles.Lookup`, appropriate diagnostic APIs |
| Redefine an already-defined hidden class | **No** | `redefineClasses` is rejected |
| Retransform an already-defined hidden class | **No** | `retransformClasses` is rejected |
| Edit bytecode before **creating a new hidden class** | **Yes**, if you own it and can produce valid bytes | Transform bytes before `Lookup.defineHiddenClass` |
| Create a new hidden class to run new logic | **Yes** | `Lookup.defineHiddenClass`; manage new identity and references |

**Do not confuse with profilers:** a tool may report stack traces, events, or metadata involving hidden classes depending on its tracking mechanism without needing to redefine the class. Conversely, an agent that depends strictly on retransform to inject instrumentation **after** a class has been created will hit the restriction described above.

### Snapshots and lifecycle

`getAllLoadedClasses()` returns data at the **moment of the call**; do not treat it as a permanent registry. A default hidden class can unload independently of its defining loader when no suitable references remain.

- While `Class<?>`/`MethodHandle`/instances remain held, the corresponding class can remain alive per JVM reachability rules.
- Once those references are released, the timing of garbage collector unloading is **not guaranteed**.
- Therefore, do not write tests expecting a hidden class to "disappear from `getAllLoadedClasses` immediately after `System.gc()`."

A class may appear in one snapshot and be absent in the next; that is a **lifecycle** difference, not proof that an agent successfully redefined/retransformed it.

## 11. Can `STRONG` or `NESTMATE` overcome the restriction?

The two official `MethodHandles.Lookup.ClassOption` options:

| Option | What does it solve? | Does it change `isModifiableClass(hidden)`? |
| --- | --- | --- |
| `NESTMATE` | Adds the hidden class to the lookup class's nest for valid `private` access among nestmates | **No**, still `false` |
| `STRONG` | Ties lifecycle to the defining class loader with a strong relationship like an ordinary class | **No**, still `false` |

Example:

```java
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(
                bytes,
                true,
                MethodHandles.Lookup.ClassOption.NESTMATE,
                MethodHandles.Lookup.ClassOption.STRONG);
```

This is a **snippet** requiring valid bytecode and a suitably privileged lookup; not a standalone program. The created class is **hidden**, with nest membership and lifecycle per the options, yet **not modifiable by an agent**.

**Regarding lifecycle:**

- By default, a hidden class can unload when no references keep it alive, even while its defining loader stays alive.
- With `STRONG`, the relationship between the hidden class and defining class loader is tighter, similar to an ordinary class. This can matter when a framework retains generated classes long-term.
- `STRONG` does not guarantee a specific unloading timestamp; nor does it turn the class into one discoverable by binary name.

In instrumentation scenarios, the weak/strong choice affects **memory and lifecycle management**, **not** unlocking redefine/retransform capabilities.

## 12. If a system needs to change behavior over time, how should it be designed?

### Case A: self-generating hidden classes

**Preferred:** build a versioned bytecode pipeline and an updatable dispatch point.

```text
logical behavior v1
        |
        v
generate bytes v1 ----> defineHiddenClass(v1) ---> method handle v1
                                                    |
                                                    v
                                              application router
                                                    ^
                                                    |
generate bytes v2 ----> defineHiddenClass(v2) ---> method handle v2
        ^
        |
logical behavior v2
```

In this model, class v1 and v2 have **distinct identities**. The router can switch new invocations to v2 under an appropriate synchronization policy, while in-flight work on v1 completes according to application mechanics.

You can use `volatile`, `AtomicReference`, or another dispatch mechanism to manage the reference to the current implementation. If using `MutableCallSite`, you must properly understand the API's change-publication and synchronization rules; do not assume assigning a new handle automatically makes every thread see the same value immediately.

### Case B: using a framework that creates hidden classes

- Check whether the framework exposes a **hook before the class is defined**.
- If you want to add tracing, consider instrumenting the **calling class, factory, wrapper, or public boundary** instead of trying to retransform an already-created hidden class.
- Use official tracing/metrics/logging APIs provided by the framework where appropriate.
- If generated class logic must be updated, configure the class-regeneration mechanism or swap the reference-dispatch point in the application rather than calling redefine on the hidden class.
- Check the lifecycle of retained references to avoid keeping no-longer-used classes alive forever.

### Case C: writing a profiler or diagnostic tool

- If you need to **discover** existing hidden classes, `getAllLoadedClasses` is a meaningful choice; do not substitute `getInitiatedClasses`.
- Once you have a `Class<?>`, use `isHidden()` to distinguish officially rather than parsing name suffixes.
- Do not infer "modifiable" from the fact that a tool displays the class or stack frames.
- For JVM TI tools, check capabilities, phases, and specific rules of the API you intend to call. Do not reason "JVM TI can see it, so JVM TI can redefine it."

### Case D: ordinary classes needing a hot fix

If a class is **not hidden**, you can consider `retransformClasses` or `redefineClasses` when the JVM/agent supports it **and** `isModifiableClass` is `true`. Still, you must respect redefinition restrictions—such as not arbitrarily renaming/retyping members, altering inheritance hierarchies, or changing nest/record/sealed attributes under JVM rules.

Do not use a successful example on an ordinary class to conclude that hidden classes can also be updated that way.

## 13. Common errors and how to fix them

| Symptom | Mistake / root cause | Resolution |
| --- | --- | --- |
| `isModifiableClass(hidden)` returns `false` | Treating hidden classes like ordinary classes | Accept the restriction; handle at byte-generation time or swap in a new class |
| `retransformClasses(hidden)` throws `UnmodifiableClassException` | Hidden classes are unmodifiable | Do not retry indefinitely; there is no flag to make a hidden class modifiable |
| `redefineClasses(hidden, ...)` rejected | Confusing redefinition with defining a new class | Use `defineHiddenClass` to create a new class and switch references deliberately |
| Receiving `UnsupportedOperationException` | JVM/agent lacks capability or requested change is unsupported | Inspect `is...Supported` and operation type; do not blame everything on hidden classes |
| Agent prints hidden class name yet `Class.forName` fails | Runtime name is not an ordinary binary name | Retain `Class<?>`/`Lookup`; use appropriate enumeration APIs |
| `getInitiatedClasses` omits hidden class | API intentionally lists only classes discoverable by name | Use `getAllLoadedClasses` when a loaded-class snapshot is needed |
| `getAllLoadedClasses` includes hidden class yet transformer cannot "patch" it | Observability does not imply modifiability | Design instrumentation before definition or at framework boundaries |
| Enabling `Can-Retransform-Classes: true` still cannot modify hidden class | Global capability does not change per-class modifiability | Check `isModifiableClass` and change strategy |
| Enabling `NESTMATE` or `STRONG` still gets rejected | Those options do not relate to redefine/retransform | Use options properly for nest membership or lifecycle |
| Created hidden class from new bytes yet old code still runs | Old references still hold old identity/method handles | Update router/factory/reference holders per application rules |
| `System.gc()` does not make hidden class vanish immediately | GC and class unloading have no guaranteed timestamp | Do not test using absolute unloading timing |
| Agent JAR missing `Premain-Class` | JVM cannot find the agent startup entry point | Fix `MANIFEST.MF` and run `-javaagent` properly |
| `getResourceAsStream` returns `null` | `HiddenTarget.class` not on classpath | Compile both top-level classes and verify working directory |
| Passing source text instead of classfile bytes | `defineHiddenClass` requires valid class file bytes | Compile/generate the classfile before calling |
| Tests depend on hidden class name suffix | Suffix can vary across JVMs/runs | Check `isHidden`, class identity, and execution results |

### Regarding exceptions in the example

The program catches `UnmodifiableClassException` and `UnsupportedOperationException` to prove both operations are **rejected**, but real applications should distinguish:

- **Missing capability:** agent/JVM does not support the feature.
- **Unmodifiable target:** hidden class is not among objects modifiable by the API.
- **Invalid bytes/structural changes:** for ordinary classes, this is a separate error during redefine/retransform.

Therefore, a useful log entry should include: class kind (`isHidden`), modifiability status, both capability flags, the exception class name, and action context—rather than relying solely on the exception message.

## 14. Self-practice and solutions

**Exercise 1.** A class `H` is created via `Lookup.defineHiddenClass(...)`. What do `H.isHidden()` and `inst.isModifiableClass(H)` return respectively?

**Answer:** `true` and `false`. A hidden class is a real class, yet not a valid target for agent redefinition/retransformation.

**Exercise 2.** An agent has `isRetransformClassesSupported()==true`. Can `retransformClasses(H)` succeed simply because of this flag?

**Answer:** No. You must check `isModifiableClass(H)`. For a hidden class, it is `false`.

**Exercise 3.** Why can `getAllLoadedClasses()` contain `H` while `getInitiatedClasses(loader)` does not?

**Answer:** The two APIs have different contracts: the first lists loaded classes including hidden classes; the second lists only classes that the loader can find by name and excludes hidden classes.

**Exercise 4.** A framework holds source bytecode and wants to add a logging call to a hidden class about to be created. Where should it add it?

**Answer:** Transform the **bytes before calling `defineHiddenClass`** (then verify a valid classfile). That is pre-definition transformation, not retransformation.

**Exercise 5.** A framework already created hidden class v1 and wants to update behavior for new calls. Can it call `redefineClasses` on v1?

**Answer:** No. It can generate bytes v2, create hidden class v2, and switch the router/factory to reference v2 per application design. Objects/handles of v1 do not switch automatically.

**Exercise 6.** Does specifying `ClassOption.STRONG` make a hidden class modifiable?

**Answer:** No. `STRONG` changes the lifecycle relationship with the loader, unrelated to retransform/redefine permissions.

**Exercise 7.** In the example, why is `hidden.answer=OK` even though `hidden.modifiable=false`?

**Answer:** `isModifiableClass` only asks about the ability to **modify the definition**, not the ability to **execute**. A valid lookup/method handle still works.

**Exercise 8.** When `Can-Retransform-Classes` is missing and `retransformClasses(hidden)` is called, why shouldn't you always assert the thrown exception must be `UnmodifiableClassException`?

**Answer:** The JVM may reject earlier due to unsupported capability and throw `UnsupportedOperationException`. Inspect capability status and the actual exception type.

**Exercise 9.** If an agent can list a hidden class from `getAllLoadedClasses`, does that mean it can inject bytecode into the already-created class?

**Answer:** No. **Observability** and **post-definition modifiability** are two independent matters.

**Exercise 10.** If a hidden class has unloaded, can its old name be used to ask a class loader to find it again via `Class.forName`?

**Answer:** No. Even while the class is alive, it has no binary name discoverable by `Class.forName`; the suffixed name is solely for runtime information.

## 15. Checklist and reference sources

### Checklist before designing tooling

- [ ] I know hidden classes are defined via `Lookup.defineHiddenClass` and identified via `Class.isHidden()`.
- [ ] I do not confuse **observing a class** with **modifying an already-defined class**.
- [ ] I know `Instrumentation.isModifiableClass(hidden)` is always `false` under the official mechanism.
- [ ] I know hidden classes **cannot be redefined/retransformed** by Java agents/JVM TI.
- [ ] I distinguish `isRetransformClassesSupported`, `isRedefineClassesSupported`, and `isModifiableClass`.
- [ ] I understand why `getAllLoadedClasses` includes hidden classes while `getInitiatedClasses` does not.
- [ ] I do not use `Class.forName(hidden.getName())` to look up hidden classes again.
- [ ] I know how to control bytes **before** `defineHiddenClass` and do not call that redefinition.
- [ ] I know how to generate a new hidden class when new logic is needed and manage old/new references.
- [ ] I do not treat `NESTMATE`, `STRONG`, or `--add-opens` as ways to bypass modifiability limits.
- [ ] I know hidden classes can unload independently of the loader by default, and do not test GC timing.
- [ ] I can run the two-Java-class + manifest example and explain every line of stdout accurately.

### Official documentation, still applicable

1. [Oracle JDK 25 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass`, hidden classes cannot be modified by Java agents/JVM TI agents, naming/loader/lifecycle.
2. [Oracle JDK 25 — `Instrumentation`](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): `isModifiableClass`, `isRetransformClassesSupported`, `isRedefineClassesSupported`, `getAllLoadedClasses`, `getInitiatedClasses`, `redefineClasses`, `retransformClasses`.
3. [Oracle JDK 25 — `ClassFileTransformer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): transformation callback, invocation rules, and general limits.
4. [Oracle JDK 25 — `ClassDefinition`](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): target class and replacement classfile bytes pair.
5. [Oracle JDK 25 — `MethodHandles.Lookup.ClassOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): `NESTMATE` and `STRONG`.
6. [Oracle JDK 25 — JVM Tool Interface](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html): observation APIs, tool capabilities, and redefinition/retransformation.
7. [OpenJDK JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): design rationale and hidden class rules standardized in Java 15.

**Summary:** A hidden class can **be created, executed, and observed** through appropriate APIs, yet once defined, it is **unmodifiable by `Instrumentation.retransformClasses` or `Instrumentation.redefineClasses`**. If you own the class-generation pipeline, design instrumentation **before `defineHiddenClass`**, or generate a new-version hidden class and manage reference handoff. Do not try to use agent privileges, `NESTMATE`, `STRONG`, or the class's runtime name to simulate unsupported redefine/retransform capabilities.
